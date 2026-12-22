"""Six actions the agent could not take: rename or duplicate a board, export a
note, change a setting, start a quiz or flashcards (L-chat-381).

Each wraps what the app already does (the board routes, the note export, the
preferences check, `ai/study`); none keeps a second copy of the rule. Names are
read through `names`, so "the harbour roadmap board" and "japn" still land.
"""

from __future__ import annotations

import base64
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import screensaver_asks, study
from tessellate.core import first_line
import tessellate.ai.tools.names as names
from tessellate.ai.tools._common import ToolError, _readable, _require_note, _visible
from tessellate.ai.tools.everything import board_items
from tessellate.entry import manager
from tessellate.entry.manager_text import apply_title, extract_title

#: A quiz or a deck is a handful, not the notebook: enough to start, small enough to answer in a turn.
DEFAULT_CARDS, MAX_CARDS = 5, 20


def _named_boards(items: list, title: str) -> list:
    """Boards whose name has every word (then the nearest spelling), the exact name first."""
    words = title.split()
    found = [i for i in items if all(w in i.title.lower() for w in words)]
    if not found and (near := names.fold(title, [i.title for i in items])):
        found = [i for i in items if i.title == near]
    found.sort(key=lambda i: (i.title.lower() != title, len(i.title)))
    if len(found) > 1 and found[0].title.lower() != title and len({i.title for i in found[:2]}) > 1:
        listed = ", ".join(f"“{i.title}” (#{i.id})" for i in found[:4])
        raise ToolError(f"More than one board fits: {listed}. Say which, or pass board_id.")
    return found


def _board(session: Session, args: dict):  # noqa: ANN202
    """The one board or map meant: by id, else by name (words in any order, then the nearest spelling)."""
    items = board_items(session)
    if args.get("board_id") not in (None, ""):
        found = [i for i in items if i.id == int(args["board_id"])]
    else:
        title = " ".join(str(args.get("board") or args.get("name") or "").lower().split())
        if not title:
            raise ToolError("Say which board: board (its name) or board_id.")
        found = _named_boards(items, title)
    if not found:
        raise ToolError("No board or map has that name; list_boards shows them.")
    return found[0]


def _entry(session: Session, board_id: int):  # noqa: ANN202
    from tessellate.core.database import Entry

    return session.get(Entry, board_id)


def _rename_board(session: Session, args: dict) -> dict:
    title = " ".join(str(args.get("title") or args.get("new_title") or "").split())
    if not title:
        raise ToolError("Pass title: the new name.")
    item = _board(session, args)
    entry = _entry(session, item.id)
    before = item.title
    manager.update_entry(session, entry, content=apply_title(entry.content, title))
    return {
        "board_id": item.id, "kind": item.kind, "title": extract_title(_readable(entry)) or title, "was": before,
        "label": f"ph:squares-four Renamed the {item.kind} “{before}” to “{title}”",
        "undo": {"tool": "rename_board", "arguments": {"board_id": item.id, "title": before}},
    }


def _duplicate_board(session: Session, args: dict) -> dict:
    from tessellate.api import wb_boards

    item = _board(session, args)
    copy = wb_boards.duplicate_board(item.id, session)
    return {
        "board_id": copy.id, "kind": item.kind, "title": copy.title, "copied_from": item.id, "cards": item.extra.get("cards", 0),
        "note_to_model": "The copy's cards are new notes with the same text; the original is untouched.",
        "label": f"ph:copy Duplicated the {item.kind} “{item.title}”",
        "undo": {"tool": "delete_note", "arguments": {"note_id": copy.id}},
    }


def _notes_titled(session: Session, title: str) -> list:
    """Visible notes whose title has every word (then the nearest spelling), the exact title first, newest next."""
    from tessellate.core.database import Entry

    rows = [(e, extract_title(_readable(e)) or "") for e in session.scalars(select(Entry).where(*_visible()))]
    words = title.split()
    hits = [e for e, t in rows if all(w in t.lower() for w in words)]
    if not hits and (near := names.fold(title, [t for _, t in rows])):
        hits = [e for e, t in rows if t == near]
    hits.sort(key=lambda e: (extract_title(_readable(e)).lower() != title, -(e.edited_at or e.created_at).timestamp()))
    return hits


def _note_named(session: Session, args: dict):  # noqa: ANN202
    """A note by note_id, else by the words of its title (then the nearest spelling)."""
    if args.get("note_id") not in (None, ""):
        return _require_note(session, args)
    title = " ".join(str(args.get("title") or args.get("note") or "").lower().split())
    if not title:
        raise ToolError("Say which note: note_id or title.")
    hits = _notes_titled(session, title)
    if not hits:
        raise ToolError("No note has that title; search_notes finds it.")
    return _require_note(session, {"note_id": hits[0].id})


def _export_note(session: Session, args: dict) -> dict:
    from tessellate.api.routes_entries import safe_filename
    from tessellate.api.routes_files_exports import SaveFileBody, save_generated_file

    entry = _note_named(session, args)
    content = _readable(entry)
    title = extract_title(content) or first_line.of(content)[:60] or "Untitled note"
    body = content if extract_title(content) else f"# {title}\n\n{content.strip()}"
    saved = save_generated_file(SaveFileBody(filename=safe_filename(title, "md"), content_base64=base64.b64encode(body.encode()).decode()))
    return {
        "note_id": entry.id, "title": title, "format": "markdown", "filename": saved["filename"], "path": saved["path"], "bytes": saved["bytes"],
        "download": f"/api/entries/{entry.id}/export.md",
        #: What the page does with this result: start the same download in the browser (L-chat-404).
        "client": {"download": f"/api/entries/{entry.id}/export.md"},
        "label": f"ph:export Exported “{title}” as markdown",
    }


#: A zip of a selection, not the notebook: enough for a tag or a category, small enough to read back in a turn.
MAX_EXPORT_NOTES = 500


def _export_notes(session: Session, args: dict) -> dict:
    """Several notes as the Markdown zip the Notes selection's Export writes (`build_markdown_export`), saved to the exports folder.
    Private and binned notes never go in: the same `_visible` rule every reading tool starts from."""
    from tessellate.api.routes_entries import safe_filename
    from tessellate.api.routes_files_exports import SaveFileBody, save_generated_file
    from tessellate.api.routes_settings_transfer import build_markdown_export
    from tessellate.core.database import Entry

    raw = args.get("note_ids")
    if raw not in (None, "", []):
        wanted = [int(i) for i in (raw if isinstance(raw, list) else [raw])]
        found = list(session.scalars(select(Entry).where(Entry.id.in_(wanted), *_visible())))
        label = f"{len(found)} chosen notes"
        if len(found) < len(set(wanted)):
            raise ToolError("Some of those notes are missing, binned or private, so none were exported; list them again with search_notes.")
    else:
        found, parts = _pool(session, args)
        label = " and ".join(parts)
    if not found:
        raise ToolError("No notes match, so nothing was exported.")
    if len(found) > MAX_EXPORT_NOTES:
        raise ToolError(f"That is {len(found)} notes; {MAX_EXPORT_NOTES} is the most one export holds. Narrow it by tag or category.")
    zipped = build_markdown_export(session, [e.id for e in found])
    saved = save_generated_file(SaveFileBody(filename=safe_filename(f"notes {label}"[:60], "zip"), content_base64=base64.b64encode(zipped).decode()))
    return {
        "count": len(found), "format": "markdown zip", "filename": saved["filename"], "path": saved["path"], "bytes": saved["bytes"],
        "note_ids": [e.id for e in found][:50],
        "label": f"ph:export Exported {len(found)} notes ({label}) as a markdown zip",
    }


#: What a person can ask for by name, and the preference it moves. Only what the server holds and validates:
#: looks and text size live in the browser (device-only): `_device_setting` hands the page the value.
SETTINGS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "companion": ("desktop_companion", "switch", ("desktop companion", "corner companion", "the companion")),
    "spell check": ("spelling_variant", "spelling", ("spelling", "spellcheck", "spell checker", "autocorrect")),
    "night run": ("autonomous_tasks_enabled", "switch", ("night shift", "overnight", "overnight pass", "night pass", "background tasks", "autonomous tasks")),
    "persona": ("active_persona", "persona", ("voice", "personality", "assistant persona")),
    "personas off": ("personas_off", "switch", ("persona voice", "plain answers")),
    "battery saver": ("battery_efficient_mode", "switch", ("battery mode", "battery efficient", "battery")),
    "update bar": ("show_update_bar", "switch", ("update banner", "update notice")),
}
#: What a never-set preference reads as, so a first change can still be undone.
_DEFAULTS = {"active_persona": "Atlas", "spelling_variant": "auto"}
_DEVICE_ONLY = ("text size", "font size", "zoom", "theme", "dark mode", "density", "motion", "screensaver", "screen saver")
_TEXT_SIZES = {"small": "small", "smaller": "-1", "normal": "normal", "default": "normal", "large": "large", "larger": "+1", "bigger": "+1", "big": "+1", "huge": "large", "tiny": "small"}
_THEMES = {"light": "light", "dark": "dark", "system": "system", "auto": "system"}


def _device_setting(wanted: str, raw) -> dict:  # noqa: ANN001
    """A setting the browser keeps (text size, zoom, theme): nothing is written here, the result carries the value
    for the page to apply (`client.setting`, L-chat-403). The page puts back what was showing for Undo."""
    text = " ".join(str(raw if raw is not None else "").lower().split())
    if "saver" in wanted:
        if (patch := screensaver_asks.asked(raw)) is None:
            raise ToolError("Screensaver is start, on, off, a scene (companion at home, companion at rest, constellation, clock) or a wait of 1 to 60 minutes.")
        key, value, said = "screensaver", patch, screensaver_asks.label(patch, past=True)
    elif "zoom" in wanted:
        percent = re.sub(r"\s*%$", "", text)
        if not percent.isdigit() or not 50 <= int(percent) <= 200:
            raise ToolError("Zoom is a percentage between 50 and 200.")
        key, value, said = "zoom", percent, f"Zoom is now {percent}%"
    elif "text" in wanted or "font" in wanted:
        if text not in _TEXT_SIZES:
            raise ToolError("Text size is small, normal or large (or bigger, smaller).")
        key, value = "fontsize", _TEXT_SIZES[text]
        said = {"+1": "The text is one step larger", "-1": "The text is one step smaller"}.get(value, f"Text size is now {value}")
    elif "theme" in wanted or "dark mode" in wanted:
        if "dark mode" in wanted:
            text = {"on": "dark", "off": "light"}.get(text, text)
        if text not in _THEMES:
            raise ToolError("Theme is light, dark or system.")
        key, value = "theme", _THEMES[text]
        said = f"Theme is now {value}"
    else:
        raise ToolError(f"“{wanted}” is kept on this device, so only Settings, Appearance can change it. Open settings for the person instead.")
    return {"setting": wanted, "value": value, "client": {"setting": {"key": key, "value": value}}, "label": f"ph:gear {said}"}
_ON, _OFF = {"on", "true", "yes", "enable", "enabled", "1", "show"}, {"off", "false", "no", "disable", "disabled", "0", "hide"}


def _setting_key(wanted: str) -> str | None:
    import tessellate.ai.tools.names as _names

    pool = {**{k: k for k in SETTINGS}, **{a: k for k, (_, _, al) in SETTINGS.items() for a in al}}
    near = _names.fold(wanted, pool)
    return pool.get(near) if near else None


def _persona_names(session: Session) -> list[str]:
    from tessellate.ai.greeting_voice_tables import BUILTIN_VOICE
    from tessellate.core import deps

    mine = [str(p.get("name")) for p in deps.get_config().get_preference("personas", []) or [] if isinstance(p, dict) and p.get("name")]
    return list(dict.fromkeys([*BUILTIN_VOICE, *mine]))


def _switch(key: str, text: str) -> tuple[bool, str]:
    if text not in _ON | _OFF:
        raise ToolError("value is on or off.")
    return text in _ON, f"The {key} is {'on' if text in _ON else 'off'}"


def _setting_value(session: Session, key: str, shape: str, raw) -> tuple[object, str]:  # noqa: ANN001
    """The value a request means for this kind of setting, and what to say about it."""
    text = str(raw).strip().lower() if raw is not None else ""
    if shape == "persona":
        known = _persona_names(session)
        if not (picked := names.fold(str(raw or ""), known)):
            raise ToolError("Persona is one of: " + ", ".join(known) + ".")
        return picked, f"Persona is now {picked}"
    if shape == "spelling":
        if text in _OFF:
            return "off", "Spell check is off"
        if text in _ON or text in ("auto", ""):
            return "auto", "Spell check is on"
        return text, f"Spelling set to {text}"
    return _switch(key, text)


def _set_setting(session: Session, args: dict) -> dict:
    from tessellate.api.settings_apply import _apply_preference
    from tessellate.core import deps

    wanted = " ".join(str(args.get("setting") or args.get("name") or "").lower().split())
    if not wanted:
        raise ToolError("Pass setting: " + ", ".join(SETTINGS) + ".")
    if any(d in wanted for d in _DEVICE_ONLY):
        return _device_setting(wanted, args.get("value"))
    if (key := _setting_key(wanted)) is None:
        raise ToolError("That setting is not one I can change. I can change: " + ", ".join(SETTINGS) + ".")
    pref, shape, _ = SETTINGS[key]
    config = deps.get_config()
    before = config.get_preference(pref, _DEFAULTS.get(pref))
    value, said = _setting_value(session, key, shape, args.get("value"))
    try:
        _apply_preference(config, session, pref, value)
    except Exception as exc:  # the route's own validation, told to the model as a fixable error
        raise ToolError(str(getattr(exc, "detail", exc))) from exc
    result = {"setting": key, "preference": pref, "value": value, "was": before, "label": f"ph:gear {said}"}
    if before is not None:
        result["undo"] = {"tool": "set_setting", "arguments": {"setting": key, "value": before if shape in ("persona", "spelling") else ("on" if before else "off")}}
    return result


def _topic_pool(pool: list, topic: str) -> list:
    """The notes whose title or text has every word of the topic; all of them when none does."""
    words = [w for w in topic.split() if len(w) > 2]
    return [e for e in pool if all(w in (extract_title(_readable(e)) or "").lower() or w in _readable(e).lower() for w in words)] or pool


def _pool(session: Session, args: dict) -> tuple[list, list[str]]:
    """The notes a tag, a category and a topic's words narrow the notebook to, and how to say so."""
    from tessellate.ai.tools._common import _category_clause
    from tessellate.core.database import Entry

    tag, cat = str(args.get("tag") or "").strip(), str(args.get("category") or "").strip()
    topic = " ".join(str(args.get("topic") or "").lower().split())
    if not (tag or cat or topic):
        raise ToolError("Say what to study: note_id or title, a tag, a category or a topic.")
    where = [*_visible(), *([_category_clause(session, cat)] if cat else [])]
    pool = list(session.scalars(select(Entry).where(*where)))
    label = [f"the {cat} category"] if cat else []
    if tag:
        tag = names.tag(session, tag)
        pool = [e for e in pool if tag.lower() in {t.lower() for t in manager.entry_tags(e)}]
        label.append(f"the tag {tag}")
    if topic:
        pool = _topic_pool(pool, topic)
        label.append(topic)
    return pool, label


def _cards_from(session: Session, args: dict) -> tuple[list, list[str]]:
    """The study cards in the notes asked for: one note, a tag, a category, or a topic's words."""
    if args.get("note_id") not in (None, "") or args.get("note") or args.get("title"):
        notes = [_note_named(session, args)]
        label = [f"“{extract_title(_readable(notes[0])) or 'the note'}”"]
    else:
        notes, label = _pool(session, args)
    deck: list = []
    texts = [_readable(entry) for entry in notes]
    facts = len(texts) == 1 or study.pool_needs_facts(texts)
    for text in texts:
        deck += study.cards(text, facts=facts)
    return deck, label


def _study(session: Session, args: dict, kind: str) -> dict:
    deck, label = _cards_from(session, args)
    if not deck:
        raise ToolError("Those notes hold nothing to ask about yet: no definitions, lists or question-and-answer lines.")
    count = max(1, min(int(args.get("count") or DEFAULT_CARDS), MAX_CARDS))
    topic = " ".join(label)
    picked = study.ordered(deck, topic, count)
    rows = [{"n": i, "question": c.q, "answer": c.a, **({"from": c.where} if c.where else {})} for i, c in enumerate(picked, 1)]
    quiz = kind == "quiz"
    out = {
        "source": topic, "count": len(rows), "available": len(deck),
        "label": f"ph:exam Quiz on {topic}" if quiz else f"ph:cards Flashcards from {topic}",
    }
    if quiz:
        out["questions"] = [{"n": r["n"], "question": r["question"]} for r in rows]
        out["answer_key"] = [{"n": r["n"], "answer": r["answer"]} for r in rows]
        out["note_to_model"] = "Ask question 1 only, wait for the reply, grade it against answer_key, then ask the next. Never show the key first."
    else:
        out["cards"] = rows
        out["note_to_model"] = "Show one card at a time as **Q:** then, after the reply, **A:**."
    return out


def _start_quiz(session: Session, args: dict) -> dict:
    return _study(session, args, "quiz")


def _start_flashcards(session: Session, args: dict) -> dict:
    return _study(session, args, "flashcards")
