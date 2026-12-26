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
import functools
import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import act_registry, screensaver_asks, setting_asks
from tessellate.core import names
from tessellate.core.request_words import ACT_LEAD
from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"board_rename", "board_copy", "note_export", "notes_export", "set_setting", "study_open", "seed_examples", "update_rates"})
OWN_STEPS = frozenset({"rename_board", "copy_board", "export_note", "export_notes", "set_setting", "open_study", "seed_examples", "unseed_examples", "update_rates", "restore_rates"})

_BOARD_WORD = r"(?:board|mind ?map|map)"
_NO_NAME = frozenset({"a", "an", "the", "my", "this", "that", "it", "all", "every", "note", "notes"})
_PREPOSITION_END = lazy_compile(r"\b(?:on|in|off|from|of|to|onto|into|the|a|an|my)$", re.I)

_RENAME = lazy_compile(rf"{ACT_LEAD}(?:rename|retitle)\s+(?:the |my )?(?P<old>.+?)\s+{_BOARD_WORD}\s+(?:to|as)\s+(?P<new>.+)$", re.I)
_RENAME_NAMED = lazy_compile(rf"{ACT_LEAD}change the name of\s+(?:the |my )?(?P<old>.+?)\s+{_BOARD_WORD}\s+to\s+(?P<new>.+)$", re.I)
_COPY = (
    lazy_compile(rf"{ACT_LEAD}(?:duplicate|copy|clone)\s+(?:the |my )?(?P<n>.+?)\s+{_BOARD_WORD}$", re.I),
    lazy_compile(rf"{ACT_LEAD}make a copy of\s+(?:the |my )?(?P<n>.+?)\s+{_BOARD_WORD}$", re.I),
)
_EXPORT = lazy_compile(
    rf"{ACT_LEAD}(?:export|download)\s+(?:the |my )?(?P<n>.+?)(?:\s+(?:note|document|doc))?(?:\s+(?:as|to|in)\s+(?:a\s+)?(?P<f>markdown|md|text|txt|pdf|html|word|docx))?$", re.I)
#: Several notes as one zip (L-chat-1647): by tag, category or topic.
_EXPORT_MANY = lazy_compile(
    rf"{ACT_LEAD}(?:(?:export|download|zip up|zip|bundle(?: up)?)\s+(?:all\s+)?(?:of\s+)?(?:the |my )?notes?)\s+(?P<by>tagg?ed|with the tag|in the|in|about|on)\s+(?:the\s+)?[\"“']?(?P<v>.+?)[\"”']?(?:\s+(?:category|tag|topic|folder))?(?:\s+(?:as|to|in|into)\s+(?:a\s+)?(?:zip|zip file|archive|markdown zip))?$", re.I)
_MARKDOWN = frozenset({"", "markdown", "md", "text", "txt"})
_STUDY_OPEN = lazy_compile(
    rf"{ACT_LEAD}(?:review|resume|continue|reopen|go back to|pick up)\s+(?:my |the |our |that |last )?(?P<what>[\w' -]{{0,60}}?)\s*(?P<kind>flash\s?-?cards?|decks?|quiz(?:zes)?)(?:\s+again)?$", re.I)

_SEED = lazy_compile(rf"{ACT_LEAD}(?:add|load|insert|try|use|give me|put in|show me)\s+(?:me\s+)?(?:the |some |a |my |your )?(?:example|sample|demo|starter)\s+(?:notes?|notebook|data)(?:\s+(?:please|pls|now))?$", re.I)

#: "Update rates" is the button's own words; anything longer has to say which rates.
#: "rares" is a slip that is a word of its own, so the typo repair leaves it; after "exchange" it is nothing else.
_RATES = lazy_compile(
    rf"{ACT_LEAD}(?:update(?: the)? rates|(?:update|refresh|get|fetch|download|renew)\s+(?:me\s+)?(?:the |my )?(?:(?:latest|newest|current|new|today['’]?s)\s+)?(?:exchange|currency|conversion)\s+(?:rates?|rares))"
    r"(?:\s+from the (?:european central bank|ecb|bank))?(?:\s+(?:please|pls|now|today|for me))*$", re.I)

_ON_OFF = r"(?P<on>on|off|of)"
_TURN = (
    lazy_compile(rf"{ACT_LEAD}(?:turn|switch|set)\s+(?P<on>on|off|of)\s+(?:the |my )?(?P<what>.+)$", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:turn|switch)\s+(?:the |my )?(?P<what>.+?)\s+{_ON_OFF}$", re.I),
    lazy_compile(rf"{ACT_LEAD}(?P<on>enable|disable|stop|start|hide|show)\s+(?:the |my )?(?P<what>.+)$", re.I),
    #: "set the spell checker to off", "spellchecker off": the value last, with or without a verb.
    lazy_compile(rf"{ACT_LEAD}(?:set\s+)?(?:the |my )?(?P<what>.+?)\s+(?:to\s+)?{_ON_OFF}$", re.I),
)
_HOW = (r"(?P<how>extra[- ]large|extra[- ]small|largest|biggest|smallest|bigger|larger|smaller|small|normal|default|regular|medium|standard|large|big|huge|tiny|up|down)")
_TEXT_NOUN = r"(?:text|font|writing|type)"
_TEXT_STEP = lazy_compile(
    rf"{ACT_LEAD}(?:make|set|turn|increase|decrease|reduce|raise|lower|bump)\s+(?:up\s+)?(?:the |my )?{_TEXT_NOUN}(?:\s+size)?\s*(?:a bit |a little |much )?(?:to |up |down )?{_HOW}$", re.I)
_TEXT_SIZE = lazy_compile(rf"{ACT_LEAD}(?:(?:make|set|change)\s+)?(?:the |my )?{_TEXT_NOUN} size\s*(?:to\s+|is\s+)?{_HOW}$", re.I)
_TEXT_NUDGE = lazy_compile(rf"{ACT_LEAD}(?P<d>increase|raise|bump(?: up)?|enlarge|grow|decrease|reduce|lower|shrink)\s+(?:the |my )?{_TEXT_NOUN}(?:\s+size)?$", re.I)
_PERSONA_TAIL = r"(?:\s+(?:from now on|please|now))*$"
_PERSONA = (
    lazy_compile(rf"{ACT_LEAD}(?:change|switch|set|swap)\s+(?:my |the )?persona\s+to\s+(?:the )?(?P<n>.+?)(?:\s+persona)?{_PERSONA_TAIL}", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:use|switch to|be|put on|wear|activate|go with|try)\s+(?:the |my )?(?P<n>.+?)\s+persona{_PERSONA_TAIL}", re.I),
    lazy_compile(rf"{ACT_LEAD}(?:use|switch to|activate|go with|try)\s+(?:the |my )?persona\s+(?:called |named )?(?P<n>.+?){_PERSONA_TAIL}", re.I),
    lazy_compile(rf"^(?:i want|i['’]d like|i would like|give me|let me have|let['’]s have)\s+(?:the |a )?(?P<n>.+?)\s+persona{_PERSONA_TAIL}", re.I),
)

#: What a sentence calls each setting (`act_registry.SETTING_NAMES`, where the out-of-scope reader reads them too).
_NAMES = act_registry.SETTING_NAMES

#: One setting: where it is kept (`server` is a preference, `page` the browser's), its key, the value for on and
#: off, how the card names it, and what Undo restores when nothing is known (the page patches in the real one).
SETTINGS: dict[str, dict] = {
    "companion": {"store": "page", "key": "avatar-buddy", "on": "persona", "off": "off", "noun": "the corner companion"},
    "desktop_companion": {"store": "server", "key": "desktop_companion", "on": True, "off": False, "noun": "the desktop companion", "default": False},
    "spelling": {"store": "server", "key": "spelling_variant", "on": "auto", "off": "off", "noun": "spell check", "default": "auto"},
    "grammar": {"store": "server", "key": "grammar_check", "on": True, "off": False, "noun": "grammar check", "default": True},
    #: Inverted on purpose: the stored key is `personas_off`, so "on" (personas shown) stores False and "off" stores True.
    "personas": {"store": "server", "key": "personas_off", "on": False, "off": True, "noun": "personas", "default": False},
    "night": {"store": "server", "key": "autonomous_tasks_enabled", "on": True, "off": False, "noun": "the night run ({name:tidyRun|low})", "default": False},
}
_OFF_WORDS = frozenset({"off", "of", "disable", "stop", "hide"})
_SIZE_WORD = {
    "bigger": "+1", "larger": "+1", "big": "+1", "up": "+1", "smaller": "-1", "down": "-1", "small": "small", "normal": "normal", "large": "large",
    "largest": "large", "biggest": "large", "huge": "large", "extra large": "large", "smallest": "small", "tiny": "small", "extra small": "small",
    "default": "normal", "regular": "normal", "medium": "normal", "standard": "normal",
}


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
                return {"intent": "set_setting", "setting": setting, "value": found.group("on").lower() not in _OFF_WORDS}
    return None


def _read_text_size(text: str) -> dict | None:
    found = _TEXT_STEP.match(text) or _TEXT_SIZE.match(text)
    if found:
        return {"intent": "set_setting", "setting": "text", "value": _SIZE_WORD[re.sub(r"[- ]+", " ", found.group("how").lower())]}
    nudge = _TEXT_NUDGE.match(text)
    return {"intent": "set_setting", "setting": "text", "value": "+1" if nudge.group("d").lower().split()[0] in ("increase", "raise", "bump", "enlarge", "grow") else "-1"} if nudge else None


def _read_persona(text: str) -> dict | None:
    for pattern in _PERSONA:
        if found := pattern.match(text):
            if name := _named(found.group("n")):
                return {"intent": "set_setting", "setting": "persona", "name": name}
    return None


#: Every plain way of changing the voice, built over the persona names the person has, a closed set: a verb
#: and a real name is the persona act before any note search reads the words (L-chat-796). A bare name
#: ("coach") or "use coach" with nothing after it stays a notes search: a note may be titled so.
_SWITCH_TO = r"(?:(?:switch|change|swap|flip)\s+(?:back\s+)?|(?:go|come|get)\s+back\s+)(?:over\s+)?to\s+(?:the |my )?{n}(?:\s+(?:persona|mode|voice))?(?:\s+again)?"
_USE_AGAIN = r"(?:use|activate|go with|try|put on|wear|be)\s+(?:the |my |a )?{n}\s+(?:again|persona|mode|voice)"
_BE_THE = r"be\s+(?:the |a |my )?{n}"
_MAKE_ACTIVE = r"(?:make|set)\s+(?:the |my )?{n}\s+(?:persona\s+)?(?:the\s+)?(?:active|current|main)(?:\s+persona)?"
_ANSWER_AS = r"(?:answer|speak|respond|reply|talk|write)(?:ing)?\s+(?:to me\s+)?as\s+(?:the |a |my )?{n}"
_CHANGE_WHO = r"(?:change|switch|set)\s+(?:who|which persona|the voice that)\s+answers?\s+(?:to|with)\s+(?:the )?{n}"
_YOUR_PERSONA = r"(?:change|switch|set|swap)\s+(?:your|the|my) persona\s+to\s+(?:the )?{n}"
_I_WANT = r"(?:i want|i['’]d like|i would like)\s+(?:the |my )?{n}(?:\s+persona)?"
_PERSONA_N = r"persona\s*[:=]?\s+(?:the )?{n}"
_N_MODE = r"{n}\s+(?:mode|persona|voice)"
_PERSONA_FORMS = (_SWITCH_TO, _USE_AGAIN, _BE_THE, _MAKE_ACTIVE, _ANSWER_AS, _CHANGE_WHO, _YOUR_PERSONA, _I_WANT, _PERSONA_N, _N_MODE)


def _read_persona_switch(text: str) -> dict | None:
    """"Switch to coach", "use atlas again", "go back to atlas", "be the analyst", "make coach the active persona"."""
    try:
        names = tuple(_persona_names())
    except Exception:  # noqa: BLE001  (no config yet: the built-in personas are still real names)
        from tessellate.ai import librarian

        names = tuple(str(p["name"]) for p in librarian.BUILTIN_PERSONAS)
    if not names:
        return None
    for form in _PERSONA_FORMS:
        found = _form(form, names).match(" ".join(text.split()).rstrip(" .!"))
        if found:
            said = found.group("n").casefold()
            return {"intent": "set_setting", "setting": "persona", "name": next(n for n in names if n.casefold() == said)}
    return None


@functools.lru_cache(maxsize=64)
def _form(form: str, names: tuple[str, ...]) -> re.Pattern:
    named = "(?P<n>" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + ")"
    return re.compile(rf"{ACT_LEAD}{form.format(n=named)}{_PERSONA_TAIL}", re.I)


def _read_board(text: str) -> dict | None:
    for pattern in (_RENAME, _RENAME_NAMED):
        if (found := pattern.match(text)) and (old := _named(found.group("old"))) and (new := _text(found.group("new"))):
            return {"intent": "board_rename", "name": old, "title": new}
    for pattern in _COPY:
        if (found := pattern.match(text)) and (name := _named(found.group("n"))):
            return {"intent": "board_copy", "name": name}
    return None


#: "notes tagged home", slips included: a selection said badly, never a note's title (L-chat-1647).
_SELECTION = lazy_compile(r"^(?:all\s+)?(?:(?:my|the)\s+)?n\w{2,5}\s+(?:tag\w*|categor\w*|about|with)\b", re.I)


def _read_export(text: str) -> dict | None:
    found = _EXPORT.match(text)
    name = _named(found.group("n")) if found else ""
    if _SELECTION.match(name):
        return None
    return {"intent": "note_export", "name": name, "format": (found.group("f") or "markdown").lower()} if name else None


def _read_export_many(text: str) -> dict | None:
    found = _EXPORT_MANY.match(text)
    value = _named(found.group("v")) if found else ""
    if not value:
        return None
    by = found.group("by").lower()
    key = "tag" if by in ("tagged", "taged", "with the tag") else "category" if by in ("in the", "in") else "topic"
    return {"intent": "notes_export", key: value}


def _read_study(text: str) -> dict | None:
    found = _STUDY_OPEN.match(text)
    if not found:
        return None
    return {"intent": "study_open", "kind": "quiz" if found.group("kind").lower().startswith("quiz") else "deck", "name": _text(found.group("what"))}


def _read_seed(text: str) -> dict | None:
    return {"intent": "seed_examples"} if _SEED.match(text) else None


def _read_rates(text: str) -> dict | None:
    return {"intent": "update_rates"} if _RATES.match(text) else None


def _read_session(text: str, reminder) -> dict | None:  # noqa: ANN001
    from tessellate.ai import reminder_parser

    if (asked := reminder_parser.session_ask(text)) is None:
        return None
    said = reminder(f"remind me to have a {asked[0]} {asked[1]}")
    return said if said and said.get("intent") == "reminder" else None


def read(text: str, reminder) -> dict | None:  # noqa: ANN001
    """The act `text` is, or None. `reminder` reads "remind me to ..." from a sentence."""
    for reader in (_read_board, _read_export_many, _read_export, _read_study, _read_seed, _read_rates, setting_asks.read_act, _toggle, _read_text_size, _read_persona, _read_persona_switch):
        if found := reader(text):
            return found
    return _read_session(text, reminder)


# --- plan -------------------------------------------------------------------------------


def _one(titles: dict[str, int], wanted: str, what: str) -> tuple[str | None, str]:
    from tessellate.ai.surface_acts import _one as one

    name, why = one(list(titles), wanted)
    if name is None:
        return None, f"I found no {what} called “{wanted}”." if why == "none" else why
    return name, ""


def _say(c: dict, label: str, steps: list[dict], items: list | None = None) -> dict:
    return {"line": c["confirm"](label), "card": c["card"](label, steps, [], items or [])}


def _plan_board(session: Session, parsed: dict, c: dict) -> dict:
    from tessellate.ai.surface_acts import boards as titled_boards

    boards = titled_boards(session)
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


def _plan_export_many(parsed: dict, c: dict) -> dict:
    by = next(k for k in ("tag", "category", "topic") if parsed.get(k))
    value = parsed[by]
    phrase = {"tag": f"tagged “{value}”", "category": f"in “{value}”", "topic": f"about “{value}”"}[by]
    return _say(c, f"Export the notes {phrase} as a markdown zip", [{"name": "export_notes", "arguments": {by: value}}])


def _persona_names() -> list[str]:
    from tessellate.ai import librarian
    from tessellate.core import deps

    #: peek, not get: reading a message must not start the app (test_connected_results).
    config = deps.peek_config()
    saved = config.get_preference("personas", []) if config is not None else []
    stored = [str(p.get("name") or "") for p in saved or [] if isinstance(p, dict)]
    return list(dict.fromkeys([n for n in (*(str(p["name"]) for p in librarian.BUILTIN_PERSONAS), *stored) if n]))


def _role_persona(wanted: str) -> dict | None:
    """A role the voices know ("pirate") with no saved persona by that name: the persona it would be."""
    from tessellate.ai import persona_roles

    role = re.sub(r"^(?:an?|the)\s+", "", wanted).strip()
    if role not in persona_roles.ROLES:
        return None
    return {"name": role.title(), "prompt": f"You are a {role}. Answer from the user's notes in the voice of a {role}, and keep every fact, name, date and number exactly as the notes give it."}


def _persona(parsed: dict, c: dict) -> dict:
    names = _persona_names()
    wanted = parsed["name"].casefold()
    exact = [n for n in names if n.casefold() == wanted]
    made = None if exact else _role_persona(wanted)
    near = exact or ([made["name"]] if made else difflib.get_close_matches(parsed["name"], names, n=1, cutoff=0.6) or [n for n in names if wanted in n.casefold()][:1])
    if not near:
        return {"line": f"I have no persona called “{parsed['name']}”. The ones you have: {', '.join(names[:8])}."}
    from tessellate.core import deps

    key = "active_persona"
    arguments = {"store": "server", "key": key, "value": near[0], "previous": deps.get_config().get_preference(key, "Atlas")}
    if made:
        arguments["make"] = made
    label = f"Make a {near[0]} persona and switch to it" if made else f"Switch the persona to {near[0]}"
    return _say(c, label, [{"name": "set_setting", "arguments": arguments}])


def _plan_setting(parsed: dict, c: dict) -> dict:
    setting = parsed["setting"]
    if setting == "screensaver":
        return screensaver_asks.plan(parsed, c, _say)
    if setting in setting_asks.CHOICES:
        return setting_asks.plan(parsed, c, _say)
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
    label = f"{'Turn on' if parsed['value'] else 'Turn off'} {names.plain(meta['noun'])}"
    return _say(c, label, [{"name": "set_setting", "arguments": {"store": meta["store"], "key": meta["key"], "value": value, "previous": previous}}])


def _decks(session: Session, kind: str):  # noqa: ANN202
    from tessellate.entry import study_sets
    from tessellate.repo import study as repo

    shown = repo.open_sources(session)
    found = [(d, study_sets.marked(d)) for d in repo.marked_rows(session) if shown(d)]
    return sorted(((d, m) for d, m in found if m and m.get("kind") == kind), key=lambda pair: str(pair[0].updated_at or ""), reverse=True)


def saved_decks(session: Session, name: str = "") -> list[tuple[str, str]]:
    """(name, the line that runs it) for each saved flashcard deck the words name, newest first: "review my flashcards"
    runs the deck in place, one card at a time (L-chat-421), so it needs the line a run starts from."""
    wanted = re.sub(r"\b(?:my|the|saved|last)\b", " ", name or "", flags=re.I).strip().casefold()
    out = []
    for doc, record in _decks(session, "deck"):
        title = doc.title.split(": ", 1)[-1]
        if not wanted or wanted in doc.title.casefold():
            out.append((title, str(record.get("retake") or "").strip() or f"Study flashcards from {title}"))
    return out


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


def _plan_seed(session: Session, c: dict) -> dict:
    from tessellate.entry import sample_notebook

    if sample_notebook.live_samples(session):
        return {"line": "The example notes are already in your notebook. Say remove the sample notes in Help, or bin them from the notes list, to start clean."}
    return _say(c, "Add the example notes (a small sample notebook, tagged sample-notebook)", [{"name": "seed_examples", "arguments": {}}])


def _plan_rates(c: dict) -> dict:
    from tessellate.ai import currency_update

    if refused := currency_update.locked():
        return {"line": refused}
    return _say(c, "Update the exchange rates: get today's list from the European Central Bank's site", [{"name": "update_rates", "arguments": {}}])


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The line and card for one of `INTENTS`. `c` is `commands`' lending (`commands._parity_helpers`)."""
    intent = parsed["intent"]
    if intent in ("board_rename", "board_copy"):
        return _plan_board(session, parsed, c)
    if intent == "note_export":
        return _plan_export(session, parsed, c)
    if intent == "notes_export":
        return _plan_export_many(parsed, c)
    if intent == "study_open":
        return _plan_study(session, parsed, c)
    if intent == "seed_examples":
        return _plan_seed(session, c)
    if intent == "update_rates":
        return _plan_rates(c)
    return _plan_setting(parsed, c)


# --- steps ------------------------------------------------------------------------------


def _rename_board(session: Session, args: dict) -> dict:
    from tessellate.core.database import Entry
    from tessellate.entry import boards
    from tessellate.entry.manager_text import extract_title

    entry = session.get(Entry, int(args.get("board_id") or 0))
    if entry is None or not entry.is_board or entry.deleted_at is not None or entry.is_private:
        return {"error": "That board could not be found."}
    before = extract_title(entry.content) or "Untitled board"
    boards.rename(session, entry.id, boards.BoardRename(title=str(args["title"])))
    return {"label": f"Renamed the board “{before}” to “{args['title']}”", "undo": {"tool": "rename_board", "arguments": {"board_id": entry.id, "title": before}}}


def _copy_board(session: Session, args: dict) -> dict:
    from tessellate.core.database import Entry, WhiteboardNode
    from tessellate.entry import boards

    entry = session.get(Entry, int(args.get("board_id") or 0))
    if entry is None or not entry.is_board or entry.deleted_at is not None or entry.is_private:
        return {"error": "That board could not be found."}
    made, title, _cards, _objects = boards.duplicate(session, entry.id)
    cards = [n.entry_id for n in session.scalars(select(WhiteboardNode).where(WhiteboardNode.board_id == made.id))]
    undo = {"tool": "batch", "steps": [{"tool": "delete_note", "arguments": {"note_id": note_id}} for note_id in (made.id, *cards)]}
    return {"label": f"Made a copy of the board, “{title} (copy)”", "undo": undo, "id": made.id}


def _export_note(session: Session, args: dict) -> dict:
    from tessellate.core.database import Document, Entry

    kind, found = str(args.get("kind") or "note"), int(args.get("id") or 0)
    row = session.get(Document if kind == "document" else Entry, found)
    if row is None or row.is_private or row.deleted_at is not None:
        return {"error": "That could not be found."}
    path = f"/documents/{found}/export.md" if kind == "document" else f"/entries/{found}/export.md"
    return {"label": "Started the markdown download", "open": {"kind": "export", "id": found, "path": path}}


def _export_notes(session: Session, args: dict) -> dict:
    """The agent's own zip step, so a typed sentence and the model write the same file (L-chat-1647)."""
    from tessellate.ai.tools.notebook_actions import _export_notes as zip_notes
    from tessellate.ai.tools._common import ToolError

    try:
        done = zip_notes(session, {k: args[k] for k in ("tag", "category", "topic") if args.get(k)})
    except ToolError as err:
        return {"error": str(err)}
    return {"label": f"Saved {done['count']} notes as {done['filename']} in the exports folder"}


def _set_server(session: Session, key: str, value) -> dict:  # noqa: ANN001
    from tessellate.entry import settings_apply
    from tessellate.core import deps

    config = deps.get_config()
    settings_apply._apply_preference(config, session, key, value)
    session.commit()
    settings_apply._wake_autonomous(config, {key})
    return {}


def _make_persona(session: Session, persona: dict) -> str:
    """Save `persona` unless one by that name is saved already; the reason when there is no room (twenty at most)."""
    from tessellate.core import deps

    saved = [p for p in deps.get_config().get_preference("personas", []) or [] if isinstance(p, dict)]
    if any(str(p.get("name", "")).casefold() == str(persona["name"]).casefold() for p in saved):
        return ""
    if len(saved) >= 20:
        return "You already have twenty saved personas: delete one in Settings, then ask again."
    _set_server(session, "personas", [*saved, {"name": str(persona["name"])[:40], "prompt": str(persona["prompt"])[:2000], "thinking_words": []}])
    return ""


def _set_setting(session: Session, args: dict) -> dict:
    store, key, value, previous = str(args.get("store") or ""), str(args.get("key") or ""), args.get("value"), args.get("previous")
    known = {(m["store"], m["key"]) for m in SETTINGS.values()} | {("server", "active_persona"), ("page", "fontsize"), ("page", "screensaver")} | setting_asks.known()
    if (store, key) not in known or (key == "screensaver" and not screensaver_asks.fits(value)):
        return {"error": "That is not a setting I change."}
    if store == "server":
        if isinstance(args.get("make"), dict) and (error := _make_persona(session, args["make"])):
            return {"error": error}
        _set_server(session, key, value)
    undo = {"tool": "set_setting", "arguments": {"store": store, "key": key, "value": previous, "previous": value}}
    label = screensaver_asks.label(value, past=True) if key == "screensaver" else f"Changed the setting “{key}”"
    return {"label": label, "undo": undo, "page": {"key": key, "value": value} if store == "page" else None}


def _open_study(session: Session, args: dict) -> dict:
    from tessellate.core.database import Document

    doc = session.get(Document, int(args.get("document_id") or 0))
    if doc is None or doc.deleted_at is not None:
        return {"error": "That saved set could not be found."}
    return {"label": f"Reopened “{doc.title}”", "open": {"kind": str(args.get("kind") or "deck"), "id": doc.id, "title": doc.title.split(": ", 1)[-1], "retake": str(args.get("retake") or "")}}


def _seed_examples(session: Session, args: dict) -> dict:
    from fastapi import HTTPException

    from tessellate.entry import sample_notebook

    try:
        made = sample_notebook.add_samples(session)
    except HTTPException:
        return {"error": "The example notes are already in your notebook."}
    ids = [int(i) for i in made["ids"]]
    cats = sample_notebook.config_categories()
    return {"label": f"Added {made['created']} example notes", "undo": {"tool": "unseed_examples", "arguments": {"ids": ids, "categories": cats}}, "ids": ids}


def _unseed_examples(session: Session, args: dict) -> dict:
    """Undo of the example notes: the notes just made go for good (their links and index with them), an edited one is binned
    instead so no words are lost, and the categories only they used are dropped."""
    from tessellate.core.database import Entry
    from tessellate.entry import manager, manager_purge, sample_notebook

    rows = [e for i in args.get("ids") or [] if (e := session.get(Entry, int(i))) is not None and e.deleted_at is None]
    for entry in (e for e in rows if e.updated_at != e.created_at):
        manager.soft_delete_entry(session, entry)
    manager_purge.purge_entries(session, [e for e in rows if e.updated_at == e.created_at])
    sample_notebook.drop_emptied_categories(session, [int(i) for i in args.get("categories") or []])
    return {"label": "Removed the example notes"}


def _update_rates(session: Session, args: dict) -> dict:
    from tessellate.ai import currency_rates, currency_update

    before = currency_rates.table_of(currency_rates.current_own(), currency_rates.current_bank())
    try:
        changed, said = currency_update.update()
    except (PermissionError, currency_update.Unavailable) as exc:
        said = currency_update.locked() or currency_update.SENTENCES[getattr(exc, "code", "unreachable")]
        return {"error": said, "said": said}
    return {"label": said, "undo": {"tool": "restore_rates", "arguments": {"table": before}} if changed else None}


def _restore_rates(session: Session, args: dict) -> dict:
    from tessellate.ai import currency_update

    currency_update.keep(args.get("table"))
    return {"label": "Put the exchange rates back"}


def run_step(session: Session, name: str, args: dict) -> dict:
    """Run one of `OWN_STEPS`; a refusal is `{"error"}`, as every step's."""
    return {"rename_board": _rename_board, "copy_board": _copy_board, "export_note": _export_note, "export_notes": _export_notes, "set_setting": _set_setting, "open_study": _open_study, "seed_examples": _seed_examples, "unseed_examples": _unseed_examples, "update_rates": _update_rates, "restore_rates": _restore_rates}[name](session, args)


__all__ = ["INTENTS", "OWN_STEPS", "SETTINGS", "plan", "read", "run_step", "json"]
