"""Acts: a Chat message read as a command, with no model (CHAT_PLAN Phase 6,
decision 38; Phase 5 (f): the owner, "or the composer can somehow call tools
and act like an agent").

The grammar is `verb object [qualifier] [when]`, read by rules the way
`ai/when.py` reads a time. The verbs (`VERBS`): remind, tag, untag, file
(into a category), rename, pin, unpin, link, unlink, delete (always
confirmed), create (a note, a meeting, a document, a mind map), add (to a
note), summarise, find, open. Archive and unarchive are read as a filing
(L-chat-46, the owner's call of 2026-11-14 over decision 42). Three stages, each testable alone:

- `parse(text, now)`: the `Command` (verb, object, when, confirm) from the
  words alone, or None. No database, no model. `read` gives the same as the
  arguments' dict; `tests/test_composer_commands.py` holds the table of
  phrasings it is measured on.
- `plan(session, parsed, note_ids)`: the exact change it would make, as the
  card the person sees (the notes it names, the category, the tags), or one
  clarifying question when its object is not one note. Nothing is written.
- `run(session, steps)`: what Confirm does. Every step goes through
  `tools.execute_tool`, the agent's own door, so the audit log, the private
  note refusal and each step's undo are the agent's; the result is one line
  and the steps that undo it.

A sentence this does not read is not a guess: `parse` returns None and the
turn goes on to the composer.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from collections import deque
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import address, anchor_acts, app_acts, board_acts, chat_acts, contact_acts, doc_acts, fact_acts, goal_acts, library_acts, object_acts, open_acts, parity_acts, rename_acts, set_acts, set_limits, surface_acts, set_words, table_sets, task_acts, task_times, template_acts, told_done, told_facts, topic_acts, when
from tessellate.ai import act_registry, act_steps, act_synonyms, background_asks, commands_targets, consent_store, every_bare, place_acts, recognise, screensaver_asks
from tessellate.ai import intent as intents, capture_said, composer_calendar, reminder_detail, reminder_sets, two_acts, undo_dates
from tessellate.ai.composer_frame import note_title
from tessellate.ai.act_registry import CONFIRM_INTENTS
from tessellate.ai.commands_when import _ahead, _clock, _how_soon, _when_words, reminder_when  # noqa: F401
from tessellate.core.lazyre import lazy_compile
from tessellate.core.limits import CHANGE_MAX
from tessellate.ai.commands_text import (_put_back, _untagged, _respellings, casual_lead, _bare_target, _cap, _content_words, _drop_article, _fold_urgent, _one_target, _without_chatter, _names_a_tag, _append_or_tag, _split_last, _tags, _target, _a_thing)
from tessellate.ai.commands_reminders import (_move_or_reschedule, _note_then_tags, _reminder, _tag, both_planned, set_step)
from tessellate.ai.commands_notes import (_clock_ask, _delete, _existing_category, _find, _meeting, _navigate, _new_note, _note_arguments, _pin,
                                          _plan_navigate)

#: The verbs of the grammar (decision 38), as said in `Command.verb`.
VERBS = ("remind", "complete", "cancel", "snooze", "tag", "untag", "file", "rename", "restore", "pin", "unpin", "link", "unlink", "delete", "create", "add", "summarise", "find", "open")
#: The intents `read` gives, each with its verb.
_VERB_OF = {
    "reminder_priority": "change", "board_rename": "rename", "board_copy": "create", "note_export": "open", "notes_export": "open", "set_setting": "change", "study_open": "open", "seed_examples": "add", "update_rates": "change", "fact_edit": "change", "goal_progress": "find", "doc_append": "add", "doc_replace": "change", "topic_rename": "rename", "topic_merge": "rename", "make_goal": "create", "goal_step": "add", "goal_tick": "change", "goal_finish": "change", "goal_delete": "delete", "goal_link": "link", "goal_set": "change", "reminder_rename": "rename", "goal_rename": "rename", "doc_rename": "rename",
    "make_template": "create", "template_section": "change", "delete_template": "delete", "show_template": "open",
    "chat_sort": "change", "chat_group": "change", "chat_rename": "rename", "chat_pin": "pin", "chat_folder": "file", "contact_add": "add", "contact_log": "add",
    "reminder": "remind", "event": "add", "tag": "tag", "untag": "untag", "move": "file", "rename": "rename", "rename_tag": "rename", "rename_category": "rename", "create_category": "create", "delete_category": "delete", "merge_categories": "rename", "delete_tag": "delete", "edit_text": "rename", "to_reminders": "remind", "run_skill": "open", "delete_document": "delete", "delete_skill": "delete", "board_card": "add", "make_map": "create", "board_shape": "add", "board_library": "add", "board_link": "link", "board_move": "move", "board_words": "rename", "board_remove": "delete", "board_restore": "restore", "map_node": "add", "map_link": "link", "make_diagram": "create", "make_document": "create", "make_skill": "add", "check_learned": "open", "remember": "add", "restore": "restore", "pin": "pin",
    "unpin": "unpin", "link": "link", "unlink": "unlink", "delete": "delete", "new_note": "create",
    "meeting": "create", "append": "add", "complete": "complete", "uncomplete": "complete", "cancel": "cancel", "snooze": "snooze", "reschedule": "snooze", "archive": "file", "unarchive": "file", "tag_many": "tag", "make_board": "create", "set_name": "rename", "set_theme": "change", "summarise": "summarise", "find": "find", "similar": "find", "open": "open", "navigate": "open", "open_object": "open",
}
#: The intents that write: each is shown as a card.
WRITE_INTENTS = frozenset({"reminder_priority", "reminder_rename", "goal_rename", "doc_rename", "doc_append", "doc_replace", "fact_edit", "make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete", "goal_link", "goal_set", "make_template", "template_section", "delete_template", "chat_sort", "chat_group", "chat_rename", "chat_pin", "chat_folder", "reminder", "tag", "untag", "move", "rename", "rename_tag", "rename_category", "create_category", "delete_category", "merge_categories", "delete_tag", "edit_text", "to_reminders", "restore", "pin", "unpin", "link", "unlink", "delete", "new_note", "meeting", "append", "complete", "uncomplete", "cancel", "snooze", "reschedule", "set_name"}) | surface_acts.INTENTS | library_acts.INTENTS | act_registry.BOARD_INTENTS | chat_acts.INTENTS | contact_acts.INTENTS | app_acts.INTENTS | topic_acts.INTENTS
#: Read only: answered at once, nothing to confirm.
READ_INTENTS = frozenset({"find", "similar", "open", "navigate", "summarise", "open_object", "goal_progress"})
#: The writes that wait for Confirm: anything that removes, renames, moves or
#: rewrites. The rest (a reminder, a new note, a pin) run at once with Undo
#: beside the line that says what was done.

#: Agent mode with no model, for anything `parse` does not read: generated
#: from the act registry (`act_registry.capability_line`), kept here by name
#: for the callers that read it as a constant.
def __getattr__(name: str) -> str:
    if name == "CAPABILITY_LINE":
        from tessellate.ai import act_registry

        return act_registry.capability_line()
    raise AttributeError(name)


#: Steps a command card may run. The registry tools are the agent's; the two
#: others are this module's own, for what no registry tool does.
RUNNABLE = frozenset(
    {"set_reminder", "add_event", "tag_note", "edit_note", "create_note", "delete_note", "restore_note", "rename_tag", "rename_category", "create_category", "delete_category", "merge_categories", "delete_tag", "move_notes",
     "pin_note", "archive_note", "link_notes", "unlink_notes", "start_meeting", "delete_reminder", "complete_reminder", "restore_reminder", "snooze_reminder", "mark_job", "set_display_name",
     "delete_document", "restore_document", "create_document", "edit_document", "edit_chats", "edit_contacts", "edit_goals", "delete_skill", "save_skill", "add_whiteboard_card", "delete_board_item", "restore_board_item", "map_from_note", "create_mindmap", "set_theme", "save_user_preference", "drop_preference",
     "add_board_shape", "place_library_item", "add_whiteboard_link", "move_board_item", "edit_board_item", "add_map_node", "link_map_nodes", "generate_diagram", "check_learned", "drop_board_link", "drop_map_node", "undo_learned_check", "rename_board", "copy_board", "export_note", "export_notes", "set_setting", "open_study", "seed_examples", "unseed_examples", "update_rates", "restore_rates", "restore_link_reasons", "save_template", "drop_template", "rename_topic", "set_topic_edits", "rename_reminder", "rename_document", "set_priorities"}
)

#: Verbs that take a tag off a note; all but "untag" need the word tag or label said.
_UNTAG_VERBS = ("untag", "remove", "take", "delete", "strip", "drop", "clear", "unlabel")
_TAG_WORD = lazy_compile(r"^(?:the |a )?(?:tags?|labels?) ", re.I)
_TAG_TAIL = lazy_compile(r" (?:tags?|labels?)$", re.I)
#: "All tags", "all of the tags", "every tag": no tag is called "all".
_EVERY_TAG = lazy_compile(r"^(?:all|every|any)(?: of)?(?: (?:the|its|their|my))?(?: of)?$", re.I)


_NOTE_ABOUT = re.compile(r"^(?:the |this |my )?(?:note|entry) (?:about|on|called|named|titled) (.+)$", re.I)


def _untag(text: str) -> dict | None:
    """"untag the budget note finance", "remove the tag travel from X",
    "take the urgent tag off this note", "strip the tag money from X"."""
    verb, _, body = text.partition(" ")
    if verb.lower() not in _UNTAG_VERBS or not body:
        return None
    lead = _TAG_WORD.match(body)
    split = _split_last(body[lead.end():] if lead else body, (" from ", " off "))
    if not split:
        named = _NOTE_ABOUT.match(body)  # "untag the note about boiler" names a note and no tag (L-chat-29)
        if named and verb.lower() in ("untag", "unlabel"):
            return {"intent": "untag", "about": _drop_article(named.group(1).strip()), "single": True, "tags": []}
        found = _note_then_tags(body) if verb.lower() in ("untag", "unlabel") else None
        return {**found, "intent": "untag"} if found else None
    tags, target = split
    tail = _TAG_TAIL.search(tags)
    if verb.lower() not in ("untag", "unlabel") and not _names_a_tag(lead, tail, tags):
        return None
    named = _drop_article(tags[: tail.start()] if tail else tags)
    if _EVERY_TAG.match(named.strip()):
        found = _untagged(["all"], target)
        return {**found, "tags": [], "every_tag": True} if found else None
    return _untagged(_tags(named), target)


#: (verb, intent, the words that split the two notes).
_LINK_VERBS = (
    ("unlink ", "unlink", (" from ", " and ")), ("disconnect ", "unlink", (" from ", " and ")),
    ("link ", "link", (" to ", " with ", " and ")), ("connect ", "link", (" to ", " with ", " and ")),
    ("relate ", "link", (" to ", " with ", " and ")), ("join ", "link", (" to ", " with ", " and ")),
    ("associate ", "link", (" to ", " with ", " and ")),
)


def _link(text: str) -> dict | None:
    low = text.lower()
    for verb, intent, seps in _LINK_VERBS:
        if low.startswith(verb):
            split = _split_last(text[len(verb):], seps)
            if not split:
                return None
            a, b = (_one_target(part.strip(), bare=True) for part in split)
            if a and b and a.get("about") and b.get("about"):
                numbered = {k: v for k, v in (("note_id", a.get("note_id")), ("other_id", b.get("note_id"))) if v is not None}
                return {"intent": intent, "about": a["about"], "other": b["about"], "single": True, **numbered}
            return None
    return None


def _rename_called(text: str) -> dict | None:
    """"call the budget note household budget", "title this note meeting notes"."""
    low = text.lower()
    head = next((h for h in ("call ", "title ", "name ", "retitle ") if low.startswith(h)), None)
    cut = low.find(" note ")
    if head is None or cut <= len(head):
        return None
    found = _one_target(text[len(head): cut + len(" note")].strip())
    #: A title is a short noun phrase: a clause before "note" is a sentence.
    if found and found.get("about") and not _bare_target(found["about"]):
        return None
    title = text[cut + len(" note "):].strip(" '\"“”")
    for lead in ("as ", "to "):
        if title.lower().startswith(lead):
            title = title[len(lead):]
    return {"intent": "rename", **found, "title": title} if found and title and len(title) <= 200 else None


def _rename(text: str) -> dict | None:
    low = text.lower()
    called = _rename_called(text)
    if called:
        return called
    body = text.split(" ", 1)[1] if low.startswith(("rename ", "retitle ")) else ""
    for lead in ("change the title of ", "change the name of ", "change my title of ", "set the title of ", "set the name of "):
        if low.startswith(lead):
            body = text[len(lead):]
    if not body:
        return None
    #: The target ends at the first " to " after the word note ("the Atlas
    #: note to Trip to Lisbon"), else at the first one: a title may hold
    #: "to"/"as" itself, a split at the last would drop its words (C41).
    cut = re.search(r"(?i)\b(?:note|doc|document|page|list)(\s+(?:to|as)\s+)", body) or re.search(r"(?i)(\s(?:to|as)\s)", body)
    if not cut or cut.start(1) <= 0:
        return None
    target, title = body[: cut.start(1)], body[cut.end():]
    found = _one_target(target.strip(), bare=True)
    title = title.strip(" '\"“”")
    if found and title and len(title) <= 200:
        return {"intent": "rename", **found, "title": title, **_other_splits(body, cut.start(1))}
    return None


def _other_splits(body: str, first: int) -> dict:
    """Every later " to " of an unquoted rename is another place the old name could end
    ("rename Trip to Spain to Trip to Portugal"): `plan` keeps the longest one that names a note (L47)."""
    alts = []
    for later in re.finditer(r"(?i)\s(?:to|as)\s", body):
        if later.start() <= first:
            continue
        found, title = _one_target(body[: later.start()].strip(), bare=True), body[later.end():].strip(" '\"“”")
        if found and found.get("about") and title and len(title) <= 200:
            alts.append({"about": found["about"], "title": title})
    return {"alts": alts} if alts else {}


#: Verbs that put words on a note; the flag says the target must be a note or
#: a list-like name, so "put this note in projects" stays a filing.
_APPEND_VERBS = {"add": False, "append": False, "put": True, "stick": True, "pop": True, "tack": True, "update": True, "write": True, "jot": True}
_APPEND_EXCEPT = ("add tag", "add the tag", "add a tag", "add label", "add the label", "add a reminder", "add a note")
_LINE_NOUN = lazy_compile(r"^(?:a |one |another )?(?:line|bullet|item|entry|point|row)s? (?:on )?(?=to |onto |on to |in |into )", re.I)
_LISTISH = ("list", "checklist", "log", "journal", "diary", "tracker")


def _colon_named(body: str, lead: str) -> bool:
    """True when `body` is `lead`, then words with no colon, then ": " ("to the Q4 report: words")."""
    if not body.lower().startswith(lead):
        return False
    rest = body[len(lead):]
    cut = rest.find(":")
    return cut > 0 and rest[cut : cut + 2] == ": "


def _append_parts(verb: str, body: str) -> tuple[str, str] | None:
    """(the words, the note's name) of "add X to Y", "add a line to Y: X",
    "append to Y: X", "update Y with X", or None."""
    body = _LINE_NOUN.sub("", body)
    low = body.lower()
    if verb == "update":
        split = body.split(" with ", 1)
        return (split[1], split[0]) if len(split) == 2 else None
    for lead in ("to ", "onto ", "on to "):
        if low.startswith(lead):
            rest = body[len(lead):]
            for sep in (": ", " saying ", " that says "):
                if sep in rest:
                    target, words = rest.split(sep, 1)
                    return words, target
            return None
    split = _split_last(body, (" to ", " onto ", " on ", " in ", " into "))
    return (split[0], split[1]) if split else None


def _starter_place(found: dict | None, target: str) -> bool:
    """The daily note, and "my journal" (a note called that, else today's): the
    composer's own (starter acts), not an append to a note found by name."""
    about = str((found or {}).get("about", "")).lower()
    return bool(re.fullmatch(r"(?:my )?(?:journal|diary)", target.strip().lower()) or about.startswith(("today", "yesterday", "tomorrow", "daily")))


def _append(text: str) -> dict | None:
    low = text.lower()
    verb, _, body = text.partition(" ")
    needs_list = _APPEND_VERBS.get(verb.lower())
    if needs_list is None or low.startswith(_APPEND_EXCEPT) or not body:
        return None
    parts = _append_parts(verb.lower(), body)
    if not parts:
        return None
    words, target = parts
    #: "add milk to my shopping list": a thing that is theirs (my, our) or a
    #: list-like name is a title, though it says no "note".
    #: "add to the Q4 report: words" names its note by the colon (R9-12), read by hand (CodeQL: polynomial regex).
    colon = any(_colon_named(body, lead) for lead in ("to ", "onto ", "on to "))
    named = colon or target.lower().startswith(("my ", "our ")) or target.lower().split(" ")[-1] in _LISTISH
    found = _one_target(target.strip(), bare=named)
    if _starter_place(found, target):
        return None
    if needs_list and not (found and (named or target.lower().rstrip().endswith(("note", "entry")))):
        return None
    words = words.strip(" '\"“”")
    return _append_or_tag(found, words)


_SUMMARISE_HEADS = (
    "summarise ", "summarize ", "sum up ", "give me a summary of ", "give me a quick summary of ", "give me a short summary of ",
    "quick summary of ", "short summary of ", "a summary of ", "summary of ", "tl;dr ", "tldr ", "recap ", "what is the gist of ",
    "what's the gist of ", "the gist of ", "gist of ",
)
_WROTE = lazy_compile(r"^(everything|all) (?:that )?i(?:'ve| have)? (?:wrote|written|noted|said) ", re.I)


def _summarise(text: str) -> dict | None:
    low = text.lower()
    for head in _SUMMARISE_HEADS:
        if low.startswith(head):
            rest = _WROTE.sub(r"\1 ", text[len(head):].strip())
            found = _target(rest) or (_one_target(rest, bare=True) if rest.lower().startswith(("my ", "our ")) else None)
            if found and found.get("about"):
                return {"intent": "summarise", "about": found["about"], **({"note_id": found["note_id"]} if found.get("note_id") is not None else {})}
            whole = re.match(r"(?:all )?(?:of )?(?:my |the )?notes\b(?: (?:from|for|in) )?(.*)$", rest, re.I)
            if whole:
                #: "summarise my notes from this week": the notes of a while.
                return {"intent": "summarise", "about": whole.group(1).strip() or "notes"}
    return None


_SIMILAR = re.compile(
    r"^(?:(?:please|can you|could you)\s+)?(?:(?:find|show|get|list|give)(?:\s+me)?\s+)?(?:(?:the|any|all|some|other|more)\s+)*(?:notes?\s+)?(?:that\s+(?:are|is)\s+)?(?:similar to|like|related to|close to)\s+(?P<t>.+?)[?.!]*$",
    re.I,
)


def _similar(text: str) -> dict | None:
    """"find notes similar to the boiler note", "similar to note 12": the notes close in meaning to one (L-chat-29)."""
    found = _SIMILAR.match(text)
    if not found or not re.search(r"\bsimilar\b|\bnotes? like\b|\bthose like\b|\bnotes? (?:related|close) to\b", text, re.I):
        return None
    #: Only a note named as one ("the boiler note", "note 12", "the lisbon one"): "similar to my dentist
    #: one you know" is the owner's search for the dentist (B27), never a bare-word target.
    target = _target(found.group("t"))
    return {"intent": "similar", **target} if target and target.get("single", True) else None


#: Arguments of an act that are the person's own words (never respelt).
OWN_WORDS = ("content", "title", "tags", "text", "said", "old", "new")


#: What an act names keeps slang as typed but a misspelling put right (the
#: lookup is helped by it); what it writes keeps every word as typed.
_WRITTEN = (*OWN_WORDS, "on_list")
#: The slots that hold a thing's own name: "the Uni mind map" was looked for as "university" (L-chat-1907).
#: A slot of the app's own words (a setting, a page) takes the spelled-out one: "change my bg" is the background.
_KEYS_NAMED = ("about", "asked", "category", "other", "name", "from", "into", "source", "a", "b", "parent", "map", "root", "chat", "folder", "contact", "section", "goal", "step", "note", "tag")


def _as_typed(found: dict, text: str, fixed: str, fixes: list) -> dict:
    """The person's own words back in the act (audit 1028 E9, 1029 C40):
    "delte my uni note" names their category Uni, not "university", and "add
    uni fees to the to-do list" writes "Uni fees". The speller served the verb."""
    pairs = _respellings(text, fixed, fixes)
    if not pairs:
        return found
    slang = [p for p in pairs if p[2]]
    out = dict(found)
    for key in _WRITTEN:
        if key in out:
            out[key] = _put_back(out[key], [p for p in pairs if " " not in p[0]])
    for key in _KEYS_NAMED:
        if slang and isinstance(out.get(key), str):
            out[key] = _put_back(out[key], slang)
    return out


def _words_as_typed(found: dict, text: str, now: datetime, locale: str | None) -> dict:
    """The act's own words from the typed reading, for the same intent."""
    from tessellate.ai import question_noise

    head, _, tail = (text or "").partition(" ")
    typed = read(text, now, locale) or (read(f"{question_noise.repair(head)} {tail}", now, locale) if tail else None)
    #: A reminder's words are cut at its time ("tmrw" is left in the typed
    #: reading), so those are taken only when they are the same length.
    if typed is None or typed.get("intent") != found.get("intent"):
        return found
    own = {k: typed[k] for k in OWN_WORDS if k in typed and k in found and (not isinstance(typed[k], str) or len(typed[k].split()) == len(str(found[k]).split()))}
    return {**found, **own}


def read_typed(text: str, now: datetime, locale: str | None = None) -> dict | None:
    """`read` of the sentence as the speller puts it right ("remnd me to pay
    rent on friday", "delte my old wifi note"), else as typed: the owner's
    typos are part of the gold (`fixtures/composer/tasks_1011.json`)."""
    from tessellate.ai import question_noise

    fixes: list = []
    fixed = question_noise.repair(question_noise.tidy(topic_acts.topic_slips_put_right(text or "")), fixed=fixes)
    found = (read(fixed, now, locale) if fixed and fixed != text else None) or read(text, now, locale)
    #: The words an act writes are the person's own, never spell-corrected
    #: ("add oat milk to the packing list" must not write "At milk"); the
    #: speller only serves the verb and the target (audit 1029 C40).
    if found is not None and fixed != text:
        found = _as_typed(_words_as_typed(found, text, now, locale), text, fixed, fixes)
    narrower = _narrower(question_noise.tidy(text or ""), found, now, locale) if text else None
    if narrower is not None:
        return narrower
    if found is not None or not text:
        return capture_said.lines_kept(found, text)
    return _slipped(question_noise.tidy(text), now, locale)


def _slipped(tidy: str, now: datetime, locale: str | None) -> dict | None:
    """One word a slip from a word the commands read ("pin the dentist noe",
    "unlnk the gym note"), read so when that makes it a command (O3)."""
    from tessellate.ai import question_noise

    takes = lambda t: read(t, now, locale) is not None  # noqa: E731
    #: A slip that lands on another word ("remiders" is "re" and "mid" and "ers", "skull") is read as the
    #: command word only when the commands then take the sentence.
    guided = question_noise.guided(tidy, takes)
    if guided:
        return read(guided, now, locale)
    #: A real word swapped for another ("oven" for "open", "last" for "list") is kept only when it makes one of the
    #: parity acts' own sentences; "oven timer" and "my last three notes" are questions, not the Clock or a list.
    real = question_noise.guided(tidy, takes, real_to=parity_acts.words() | board_acts.words() | chat_acts.words() | contact_acts.words())
    parsed = read(real, now, locale) if real else None
    return parsed if parsed and parsed.get("intent") in act_registry.SENTENCE_INTENTS | act_registry.BOARD_INTENTS | chat_acts.INTENTS | contact_acts.INTENTS | {"untag"} else None

#: Acts named by a noun the broad acts would swallow on a slip: "delete the
#: skull Weekly tidy" is the skill, not a note called "skull Weekly tidy";
#: "find noes similar to" is similar notes, "make a mid map" a mind map; "pin
#: the cht about Paris" is the saved chat, not a note called "cht about Paris".
#: "delete the Learn Spanish gaol" is the goal and "open the noe about the boiler" the note search, not a thing called that.
_NARROW = {"delete": {"delete_skill", "delete_document", "goal_delete"}, "link": {"board_link", "goal_link"}, "find": {"similar"}, "move": {"reschedule", "chat_folder"},
           "rename": {"chat_rename"}, "pin": {"chat_pin"}, "tag": {"tag_many"}, "complete": {"goal_tick"}, "open_object": {"open", "find", "similar"},
           None: {"make_map", "make_board", "similar", "board_card", "set_theme", "make_goal", "goal_step", "goal_finish", "goal_set"}}


def _narrower(tidy: str, found: dict | None, now: datetime, locale: str | None) -> dict | None:
    """The narrower act one slipped word away, when the sentence read as a
    broad one (or none); None when no such reading exists."""
    from tessellate.ai import question_noise

    wanted = _NARROW.get(found.get("intent") if found else None)
    if not wanted:
        return None
    phrases = " ".join(f"{a.label} {a.example}" for a in act_registry.ACTS.values() if a.intent in wanted).lower()
    reading = question_noise.guided(tidy, lambda t: (read(t, now, locale) or {}).get("intent") in wanted, real_to=frozenset(re.findall(r"[a-z]{4,}", phrases)))
    return read(reading, now, locale) if reading else None


#: Intent reads the typed commands through the leaf (act_registry.py says why).
act_registry.typed_reader = read_typed


def _time_of(words: str, now: datetime, locale: str | None) -> datetime | None:
    """A time said after "until" or "to" ("friday", "tomorrow 5pm", "2 hours"),
    read by the recogniser; a bare length counts from now."""
    return when.resolve(words, now, locale=locale) or when.resolve("in " + words, now, locale=locale)


#: Matched on single-spaced text (see `read`), words joined by one space, so
#: a run of blanks has one reading and the match stays linear.
_TO_THE_BIN = lazy_compile(r"^(?:move|put|send|throw|chuck) (\S+(?: \S+)*?) (?:in|into|to) the (?:bin|trash|rubbish|recycle bin|rubbish bin|trash can)$", re.I)


#: "every Monday list what is open": the act phrase is a weekly reminder whose note carries the phrasing (X15).
_EVERY_ACT = re.compile(rf"^every\s+(?P<day>{recognise.WEEKDAY_WORD.pattern}|day|morning|evening|night|weekday)\s+(?P<act>(?:list|show|summari[sz]e|tell me|find|check|review|send me)\b.+)$", re.I)


def _every_act(command: str, now: datetime, locale: str | None) -> dict | None:
    if background_asks.read(command):
        return None  # "change the background every day" is the app's own timer, not a chore to be reminded of
    found = (lambda said: _EVERY_ACT.match(said) or every_bare.match(said))(" ".join(command.split()).rstrip(".!?"))
    return _reminder(f"remind me every {found.group('day')} to {found.group('act')}", now, locale) if found else None


#: A question before a destructive verb is a question, not the order ("would you delete X?" asks what the assistant would do).
_ASKS_ABOUT_DELETING = re.compile(r"^(?:can i|could i|may i|should i|would you|how (?:do|can|would|should) i|is it ok(?:ay)? to|do i need to)\b", re.I)


def _not_the_whole(intent: str, text: str, command: str) -> bool:
    """Whether the act read is not what was asked: "can I delete the lentil soup note?" asks, and the Guide answers it
    (L-chat-533); "open the rent note and tell me how much it is" is half a look-up, and the notes or the model answer it all."""
    if intent == "delete":
        return bool(_ASKS_ABOUT_DELETING.match(_without_chatter(text).strip().lower()))
    return intent in ("find", "open", "open_object") and two_acts.asks_more(command)


def read(text: str, now: datetime, locale: str | None = None) -> dict | None:
    """The command `text` is, as {"intent", ...arguments}, or None. `locale`
    orders a numeric date in a reminder ("3/4"); none reads day first."""
    if act := screensaver_asks.at_once(text):  # its "now" and "please" go with the chatter below
        return act
    command, question, polite, urgent = _fold_urgent(_without_chatter(text))
    if not command or composer_calendar.bulk(command) or intents.asks_of_a_kind(command):
        return None
    command = two_acts.as_one(composer_calendar.restate(command))
    if (counted := set_limits.counted(command)):
        command = counted[0]
    #: "move the lentil soup note to the bin" says delete in other words.
    binned = _TO_THE_BIN.match(" ".join(command.split()))
    if binned:
        command = f"delete {binned.group(1)}"
    #: Ordinary phrasings restated first, the words as typed after (L-chat-531, `act_synonyms`).
    restated, said_plain = act_synonyms.restate(command), command[len(casual_lead(command) or ""):].lstrip(" ,")
    found = next((f for said in (restated, command) if said and (f := _every_act(said, now, locale) or _read_folded(said, question, polite, urgent, now, locale))), None)
    if found is None and casual_lead(command):
        found = _read_folded(said_plain, question, True, urgent, now, locale)
    return _of_a_set(found, (restated, command, said_plain), text, asks=bool(question and not polite))


def _of_a_set(found: dict | None, readings: tuple[str | None, ...], text: str, *, asks: bool) -> dict | None:
    """The act found, or the same act over the notes a phrase describes (`table_sets`)."""
    if not asks:
        found = set_words.read(readings, found)
        if found and found["intent"] in _NARROWED_INTENTS and (left := set_limits.dropped(text, str(readings[1])) or set_limits.in_tags(found.get("tags") or (), text)):
            found = {**found, "dropped": left}
        if found and found["intent"] in _NARROWED_TOO and set_limits.in_sentence(text, ()):
            found = {**found, "limited": text}
        if found and (counted := set_limits.counted(text)):
            found = {**found, "counted": counted[1:]}
    return None if found and _not_the_whole(found["intent"], text, str(readings[1])) else found


#: The acts on notes there already are, whose sentence may say which of them to leave alone.
_NARROWED_INTENTS = frozenset({"delete", "tag", "tag_many", "untag", "move", "archive", "unarchive", "pin", "unpin", "run_skill"})
#: The same for what is no note. Their readers take one thing by its words, so any limit is asked about.
_NARROWED_TOO = frozenset({"complete", "uncomplete", "cancel", "snooze", "reschedule", "reminder_priority", "delete_document", "delete_template", "delete_skill", "delete_tag", "delete_category", "merge_categories",
                           "goal_delete", "goal_finish", "goal_tick", "board_remove", "chat_pin", "chat_folder", "archive_chat"})


#: "call Anna": a bare imperative to a person, a task not a search. A name as typed (capitalised), a kin
#: word, "the dentist" or "my boss", and for the phone verbs a name in lower case ("call anna", B25).
_KIN = r"mum|mom|dad|nan|nana|gran|granny|grandma|grandpa|auntie|aunty|uncle"
_BARE_CALL = lazy_compile(
    rf"^(?i:(?P<verb>call|ring|phone|text|email|message|ping|whatsapp))\s+(?P<who>(?:[A-Z][\w'’-]+(?: [A-Z][\w'’-]+)?)|(?i:{_KIN})|(?i:(?:the|my|our) [a-z]+))(?P<more>\s+(?i:(?:on|at|by|about|for|tomorrow|tonight|today|this|next|in)\b).+)?$"
    rf"|^(?i:(?P<verb2>call|ring|phone))\s+(?P<who2>[a-z][a-z'’-]{{1,20}})$"
)
#: What a lower-case "call X" is not a person: a pronoun, a time or a place.
_NOT_A_PERSON = frozenset({"me", "it", "us", "back", "them", "him", "her", "you", "again", "later", "now", "today", "tomorrow", "tonight", "home", "off", "out", "up", "down", "in", "over", "this", "that", "these", "those", "ahead", "away"})


def _bare_call(text: str, now: datetime, locale: str | None) -> dict | None:
    """"call Anna" is "remind me to call Anna": the same reminder, asking when (composer-r8)."""
    found = _BARE_CALL.match(text)
    who = found and (found.group("who") or found.group("who2"))
    if not found or who.lower() in _NOT_A_PERSON or (found.group("who2") and _a_thing(who.lower())):
        return None
    if found.group("who2"):  # "call anna": the name is said with its capital
        text = f"{found.group('verb2')} {who[:1].upper()}{who[1:]}"
    return _reminder(f"remind me to {text}", now, locale)


#: "lunch with my friend at noon today": an event named with a clock time and no verb. It is a thing to be
#: reminded of, so it is offered as a reminder rather than searched for in the notes.
_BARE_EVENT = re.compile(
    r"^(?:lunch|dinner|breakfast|brunch|coffee|drinks|supper|meeting|appointment|class|lesson|interview|party|session|call|catch-?up|"
    r"(?:the )?(?:dentist|doctor|gym|haircut))\b[^?]*\b(?:at (?:\d{1,2}(?::\d\d)?\s*(?:am|pm)?|noon|midnight|midday)|\d{1,2}(?::\d\d)?\s*(?:am|pm))\b[^?]*$",
    re.I,
)


_EVENT_ASK = lazy_compile(r"^(?:please\s+)?(?:add|log|record|put|schedule|create|make)\s+(?:an?\s+)?(?:calendar\s+)?event\s+(?:called\s+|named\s+|for\s+)?(?P<rest>.+)$", re.I)


def _event_ask(text: str, now: datetime, locale: str | None) -> dict | None:
    rest = (said := _EVENT_ASK.match(" ".join(text.split()).rstrip(" .!"))) and said.group("rest")
    found = said and (_reminder(f"remind me about {rest}", now, locale) or {"text": rest[:1].upper() + rest[1:], "said": rest, "due_at": None})
    return {**found, "intent": "event", "ask": "When is the event? Say it again with the day or time, like add an event dentist Friday at 3pm."} if found else None


def _bare_event(text: str, now: datetime, locale: str | None) -> dict | None:
    """An event and its time, said with no verb, is "remind me about" it (the card asks Confirm)."""
    said = " ".join(text.split()).rstrip(" .!")
    return _reminder(f"remind me about {said}", now, locale) if _BARE_EVENT.match(said) else None


def _read_folded(command: str, question: bool, polite: bool, urgent: bool, now: datetime, locale: str | None) -> dict | None:
    for reader in (address.read_set, reminder_sets.read, set_acts.read, place_acts.read, object_acts.read_make, lambda t: parity_acts.read(t, _one_target, lambda w: _time_of(w, now, locale)), lambda t: library_acts.read(t, _one_target), board_acts.read, lambda t: app_acts.read(t, lambda r: _reminder(r, now, locale)), chat_acts.read, contact_acts.read, template_acts.read, rename_acts.read, goal_acts.read, topic_acts.read, doc_acts.read, lambda t: surface_acts.read(t, _one_target), anchor_acts.read, task_acts.read_checklist_note, _meeting, _clock_ask, lambda t: _event_ask(t, now, locale), lambda t: _reminder(t, now, locale), lambda t: task_acts.read_add(t, lambda r: _reminder(r, now, locale)),
                   task_acts.read_uncomplete, task_acts.read_complete, task_acts.read_cancel, lambda t: task_acts.read_snooze(t, lambda w: _time_of(w, now, locale)), lambda t: _bare_call(t, now, locale), lambda t: _bare_event(t, now, locale), _new_note, _untag, _tag, lambda t: _move_or_reschedule(t, lambda w: _time_of(w, now, locale)), _delete, _pin, _link, object_acts.read_rename, lambda t: object_acts.read_restore(t, _one_target), _rename,
                   _append, _similar, _summarise, open_acts.read, _navigate, fact_acts.read, _find):
        found = reader(command)
        if found is None:
            continue
        if question and not polite and found["intent"] in WRITE_INTENTS:
            # "Note: is the boiler code 4471?" asks; it does not tell.
            return None
        if urgent and found["intent"] == "reminder" and not found.get("time_given"):
            #: "asap" is when: a few minutes on, said so, and the card shows it.
            found = {**found, "due_at": now + timedelta(minutes=10), "time_given": True}
        return found
    return None


@dataclass
class Command:
    """One act, read from a sentence (decision 38): its verb, its object in
    the person's own words, when (a reminder's), whether it waits for Confirm
    (`confirm`: delete always does), and the arguments `plan` reads."""

    verb: str
    object: str
    when: datetime | None
    confirm: bool
    args: dict = field(default_factory=dict)


#: The slot that names the object of an act, by intent.
_OBJECT_KEY = {
    "navigate": "surface", "rename_tag": "old", "rename_category": "old", "merge_categories": "from", "to_reminders": "source",
    **dict.fromkeys(("new_note", "append"), "content"),
    **dict.fromkeys(("set_name", "create_category", "delete_category", "delete_tag", "run_skill", "delete_document", "delete_skill"), "name"),
    "remember": "preference",
}


def _object_of(found: dict, intent: str) -> str:
    """What the act is done to, as the card and the history name it."""
    if intent in ("reminder", "event"):
        #: The reminder's own words as typed after the time came off, first
        #: letter as typed ("call Sam"); the reminder stores them capitalised.
        return found.get("said") or found["text"]
    if intent == "meeting":
        return found.get("title") or "meeting"
    if intent in _OBJECT_KEY:
        return found[_OBJECT_KEY[intent]]
    if found.get("note_id") is not None:
        return f"note {found['note_id']}"
    return found.get("about") or found.get("title") or ("these notes" if found.get("these") else "")


def parse(text: str, now: datetime) -> Command | None:
    """The `Command` `text` is, or None for a sentence that is not one."""
    found = read(text, now)
    if found is None:
        return None
    intent = found["intent"]
    obj = _object_of(found, intent)
    return Command(
        verb=_VERB_OF[intent],
        object=obj,
        when=found.get("due_at"),
        confirm=intent in CONFIRM_INTENTS,
        args=found,
    )


# --- plan ----------------------------------------------------------------------


_NEWEST_NOTE = re.compile(r"(?:(?:my|the) )?(?:last|latest|newest|most recent|previous)(?: (?:note|entry|one))?", re.I)


def _notes_about(session: Session, about: str, single: bool) -> list:
    """The notes "about Z" names: every word of Z in the note's text or tags.

    Read as words, not by meaning, on purpose: these notes are about to be
    written to, and a write wants the notes that say the thing, not the ones
    that are near it. Ranked by the search the agent's own `search_notes`
    uses, so "the note about Z" is that search's first match.
    """
    from tessellate.core import deps
    from tessellate.entry import manager
    from tessellate.search import search_manager

    if _NEWEST_NOTE.fullmatch(about.strip()):
        #: "my last note" is the newest one, not a search for the word "last" (L-chat-500).
        newest = [e for e in manager.list_entries(session, limit=30) if not e.is_private]
        return [max(newest, key=lambda e: (e.created_at, e.id))] if newest else []
    words = _content_words(about)
    if not words:
        return []
    found = search_manager.retrieve_detailed(session, about, deps.get_embeddings(), limit=CHANGE_MAX)
    picked = []
    for entry in found.entries:
        if entry.id in found.connected_ids or entry.is_deleted:
            continue
        hay = (entry.content or "").lower() + " " + " ".join(manager.entry_tags(entry)).lower()
        if all(re.search(rf"\b{re.escape(w)}", hay) for w in words):
            picked.append(entry)
    return picked[:1] if single else commands_targets.named_first(picked, words, manager)


def _attached(session: Session, note_ids: list[int] | None) -> list:
    from tessellate.entry import manager

    out = []
    for note_id in note_ids or []:
        entry = manager.get_entry(session, int(note_id))
        if entry is not None:
            out.append(entry)
    return out


def _split_allowed(entries: list) -> tuple[list, list[dict]]:
    """(the notes a write may touch, the ones it may not, with the reason)."""
    ok, skipped = [], []
    for entry in entries[:CHANGE_MAX]:
        if entry.is_deleted:
            skipped.append({"id": entry.id, "reason": "binned"})
        elif entry.is_private:
            skipped.append({"id": entry.id, "reason": "private"})
        else:
            ok.append(entry)
    return ok, skipped


def _which(parsed: dict, session: Session, note_ids: list[int] | None) -> tuple[list, str]:
    """The notes a tag or move names, and how to say which they are."""
    if parsed.get("these"):
        return _attached(session, note_ids), "the attached notes"
    if parsed.get("note_id") is not None:
        return _attached(session, [parsed["note_id"]]), f"numbered {parsed['note_id']}"
    about = parsed.get("about") or ""
    return _notes_about(session, about, bool(parsed.get("single"))), f"about “{about}”"


CONFIRM_NOTICE = consent_store.CONFIRM_NOTICE
_SKIP_REASONS = {
    "private": "it is private", "binned": "it is in the bin", "failed": "it could not be changed", "stale": "it changed since the card was made",
    "unfound": "no open task or reminder has that name", "unclear": "more than one fits, so say it with more of its name",
}


def _card(label: str, steps: list[dict], skipped: list[dict] | None = None, items: list[str] | None = None, *, pick: bool = False) -> dict:
    """The act's card (decision 38): the exact change, the notes it names, the steps Confirm
    runs. `pick`: separate suggestions, one item for each step, so each can be unticked."""
    return {
        **({"pick": True} if pick and len(steps) > 1 else {}),
        "type": "act",
        "name": "command",
        "label": label,
        "steps": steps,
        "skipped": skipped or [],
        "items": items or [],
        "notice": CONFIRM_NOTICE,
        #: The line the composer says above the card already reads the label (`_confirm`), so the card
        #: does not repeat it (L57: the bubble said the same sentence twice). A model's proposed card
        #: has no such line; `acts.propose` takes this back.
        "label_said": True,
    }


def _skipped_said(skip: dict) -> str:
    """One skipped row as `not_done` says it: a note by its number, a task by its name."""
    why = _SKIP_REASONS.get(skip.get("reason"), "it could not be changed")
    if skip.get("id"):
        return f"note {skip['id']} ({why})"
    return f"“{skip['name']}” ({why})" if skip.get("name") else _SKIP_REASONS.get(skip.get("reason"), "a step failed")


def not_done(skipped: list[dict]) -> str:
    """One line naming each note a change left, with why ("note 12 (it is private)")."""
    if not skipped:
        return ""
    said = [_skipped_said(s) for s in skipped]
    return "Not done: " + ", ".join(said) + "."


def summarise_done(labels: list[str], skipped: list[dict], say=None) -> str:  # noqa: ANN001
    """The one line a run ends with: what was done, then what was not."""
    #: A tool's label may open with its icon ("ph:trash Moved note 13 ..."),
    #: which the page draws only at the start of a line: taken off here.
    done = "; ".join(re.sub(r"^ph:[\w-]+\s+", "", label).rstrip(".") for label in labels if label)
    if not done and len(skipped) == 1 and skipped[0].get("said"):
        return skipped[0]["said"]  # the step's own sentence says why, whole
    line = (say(done) if say else f"Done: {done}.") if done else "Nothing was changed."
    return f"{line} {not_done(skipped)}".strip()


#: Verbs a reminder opens with, left out when finding the note it is about.
_TASK_VERBS = frozenset("call ring phone text email message book buy pay send check collect pick get see meet ask tell renew cancel finish start fix write read".split())


def _reminder_note(session: Session, said: str, note_ids: list[int] | None):  # noqa: ANN202
    """The note a reminder comes from: the one attached, else the first note
    holding every word of its object ("call the dentist": the Dentist note)."""
    attached = _attached(session, note_ids)
    if len(attached) == 1:
        return attached[0]
    words = [w for w in _content_words(said) if w not in _TASK_VERBS]
    if not words:
        return None
    found = _notes_about(session, " ".join(words), single=True)
    if not found or getattr(found[0], "is_private", False):
        return None
    #: One common word in a body is not a source ("call mum" met the Lentil
    #: soup note): the object must name the title, or two words must meet
    #: (audit 1030 A16).
    title = note_title(found[0].content, size=48).lower()
    #: "mum" in "mum's lasagne ..." is a possessive of another subject, not the same task (L-chat-501).
    if len(words) < 2 and not all(re.search(rf"\b{re.escape(w)}(?!['’]s\b)", title) for w in words):
        return None
    return found[0]


def _task_into_note(session: Session, parsed: dict, note_ids: list[int] | None) -> dict | None:
    """The plan that appends a task to a note called that ("add milk to my
    to-do list"), or None when no note is."""
    if parsed.get("on_list") and not parsed.get("time_given"):
        #: "add buy stamps to my to-do": a line on the note called that, or one offered (R3-33).
        return task_acts.plan_task_line(session, parsed, _card, lambda note: note_title(note.content, size=48), _confirm)
    #: "add milk to my to-do list" when a note is called that: the note
    #: gets the line, as before tasks were acts (E10).
    #: `_fold` reads "to-do" as "to do"; a title keeps its hyphen.
    for asked in {parsed["asked"], re.sub(r"\bto do\b", "to-do", parsed["asked"])}:
        alt = _append(asked)
        if alt and not alt.get("these") and _resolve_one(session, alt.get("about"), None, False)[0] is not None:
            return _plan_one(session, alt, note_ids)
    return None


def _plan_task(session: Session, parsed: dict) -> dict:
    """Complete, cancel or snooze the task a sentence names (`task_acts`)."""
    intent = parsed["intent"]
    title = lambda note: note_title(note.content, size=48)  # noqa: E731
    if intent == "cancel":
        return task_acts.plan_cancel(session, parsed, _card, title)
    if intent in ("snooze", "reschedule"):
        from tessellate.core import deps
        from tessellate.core.config import user_now

        now = user_now(deps.get_config()).replace(tzinfo=None)
        return task_acts.plan_snooze(session, parsed, _card, title, lambda due: reminder_when(due, now), now)
    plan = task_acts.plan_uncomplete if intent == "uncomplete" else task_acts.plan_complete
    return goal_acts.or_step(session, parsed, plan(session, parsed, _card, title), _parity_helpers())  # words no task carries may be a goal's step (L-chat-732)


def _plan_reminder(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    """The card for a reminder; for two in one sentence, one card with a step for each, so neither is lost."""
    if "also" not in parsed:
        return _plan_one_reminder(session, parsed, note_ids)
    return both_planned([_plan_one_reminder(session, one, note_ids) for one in (parsed, parsed["also"])], _card)


def _plan_one_reminder(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    """The card for a reminder, or a task with a day."""
    #: "Remind you on Friday at 9: call the dentist" (INBOX 734): the
    #: person's own words after the colon, the time said against today,
    #: and the note it comes from, which the reminder is attached to.
    from tessellate.core import deps
    from tessellate.core.config import user_now

    if parsed.get("anchor"):
        parsed = anchor_acts.settle(session, parsed, user_now(deps.get_config()).replace(tzinfo=None))
    due = parsed["due_at"]
    if due is None or parsed.get("ask"):
        return {"line": parsed.get("ask", _ASK_WHAT_AND_WHEN)}
    when_said = reminder_when(due, user_now(deps.get_config()).replace(tzinfo=None), bool(parsed.get("clock_unsaid")))
    if parsed.get("no_subject"):
        #: Only a time was said: the words are asked, not stored as "5pm".
        return {"line": f"What should I remind you about {when_said}?"}
    when_said += "" if parsed.get("time_given") else " (no time was said)"
    said = parsed.get("said") or parsed["text"]
    label, arguments = set_step(parsed, when_said, said)
    note = _reminder_note(session, said, note_ids)
    if note is not None:
        arguments["note_id"] = note.id
    steps = [{"name": "set_reminder", "arguments": arguments}]
    #: A goal's step said with a day is that step's reminder (L-chat-292), so ticking it ticks the step.
    label, steps = (label, steps) if arguments.get("recurring") else goal_acts.reminder_step(session, parsed["text"], due.isoformat(), label, steps)
    card = _card(label, steps, items=[_item(note)] if note is not None else None)
    if _open_reminder_at(session, parsed["text"], due):
        #: The same words at the same time exist: said, with nothing to confirm (audit 1028 E29).
        return {"line": f"You already have a reminder “{_clip(parsed['text'], 60)}” {when_said}."}
    if dupe := _duplicate_of(session, parsed):
        return _add_another(dupe, card)
    return {"line": f"{label}.", "card": card}


#: "add an event dentist Friday 3pm": the calendar tool, the reminder reader's time, the place and people said (L-chat-1670).
def _plan_event(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:  # noqa: ARG001
    from tessellate.core import deps
    from tessellate.core.config import user_now

    due = parsed["due_at"]
    when = due and reminder_when(due, user_now(deps.get_config()).replace(tzinfo=None), bool(parsed.get("clock_unsaid")))
    label = f"Add an event {when}: {parsed.get('said') or parsed['text']}"
    return {"line": f"{label}.", "card": _card(label, [{"name": "add_event", "arguments": {"text": parsed["text"], "when": due.isoformat(), **{k: v for k, v in reminder_detail.said(parsed).items() if k in ("location", "people")}}}])} if due else {"line": parsed["ask"]}


_REMINDER_PLANS = {"reminder": _plan_reminder, "event": _plan_event}


def _add_another(what: str, card: dict) -> dict:
    """The same act twice is asked, not repeated: the card waits for Confirm
    (audit 1029 C48), so a double send never makes two."""
    return {"line": f"You already have {what}. Add another? Confirm below and I'll add it.", "card": card, "duplicate": True}


def _has_note_saying(session: Session, content: str) -> bool:
    from tessellate.core.database import Entry

    wanted = " ".join(content.split()).casefold()
    rows = session.scalars(select(Entry.content).where(Entry.deleted_at.is_(None), Entry.is_private.is_(False)).order_by(Entry.id.desc()).limit(200)).all()
    return any(" ".join((c or "").lstrip("# ").split()).casefold() == wanted for c in rows)


def _open_reminder_at(session: Session, text: str, due) -> bool:  # noqa: ANN001
    """Whether a waiting reminder says `text` at the same minute as `due`."""
    from tessellate.core.database import Reminder

    wanted = " ".join(text.split()).casefold()
    rows = session.execute(select(Reminder.text, Reminder.due_at).where(Reminder.done.is_(False), Reminder.deleted_at.is_(None)).limit(500)).all()
    minute = due.replace(second=0, microsecond=0, tzinfo=None)
    return any(" ".join((t or "").split()).casefold() == wanted and d is not None and task_times.own_wall(d).replace(second=0, microsecond=0) == minute for t, d in rows)


def _duplicate_of(session: Session, parsed: dict) -> str:
    if _has_open_reminder(session, parsed["text"]):
        return f"a reminder “{_clip(parsed['text'], 60)}”"
    like = commands_targets.like_recurring(session, parsed["text"], parsed.get("recurring") or "")
    return f"a {parsed['recurring']} reminder “{_clip(like, 60)}”" if like else ""


def _has_open_reminder(session: Session, text: str) -> bool:
    from tessellate.core.database import Reminder

    wanted = " ".join(text.split()).casefold()
    rows = session.scalars(select(Reminder.text).where(Reminder.done.is_(False), Reminder.deleted_at.is_(None)).limit(500)).all()
    return any(" ".join((t or "").split()).casefold() == wanted for t in rows)


_WHICH_NOTE = "Which note do you mean? Attach it with the paperclip, or name it, like: "


def _no_notes_to_tag_or_move(parsed: dict, which: str, intent: str) -> str:
    """What to say when no note was found to tag or move."""
    if parsed.get("these") and parsed.get("single"):
        return _WHICH_NOTE + ("tag the trip note with travel." if intent == "tag" else "move the plumber note to Home.")
    if parsed.get("these"):
        return (
            "Attach the notes first with the paperclip, or say which, like: "
            + ("tag my notes about the trip with travel." if intent == "tag" else "move my notes about the plumber to Home.")
        )
    return f"I found no note {which}, so there is nothing to {'tag' if intent == 'tag' else 'move'}."


def _tag_or_move_steps(session: Session, parsed: dict, ok: list, intent: str, what: str) -> tuple[list[dict], str]:
    """The card's steps and label, for a tag or a move of `what`."""
    if intent == "tag":
        steps = [{"name": "tag_note", "arguments": {"note_ids": [e.id for e in ok], "add": parsed["tags"]}}] if ok else []
        return steps, f"Tag {what} {' '.join(f'#{t}' for t in parsed['tags'])}"
    existing = _existing_category(session, parsed["category"])
    category = existing or parsed["category"]
    steps = [{"name": "edit_note", "arguments": {"note_id": e.id, "category": category}} for e in ok]
    return steps, f"Move {what} to {category}" + ("" if existing else " (a new category)")


def _plan_tag_or_move(session: Session, parsed: dict, note_ids: list[int] | None, intent: str) -> dict:
    """The card that tags notes or moves them to a category."""
    entries, which = _which(parsed, session, note_ids)
    if not entries:
        return {"line": _no_notes_to_tag_or_move(parsed, which, intent)}
    entries, question = commands_targets.asked_which(parsed, entries, lambda about: _resolve_one(session, about, None, False, None))
    if question:
        return {"line": question}
    ok, skipped = _split_allowed(entries)
    ok, line = _lacking_tags(ok, parsed, which, intent)
    if line:
        return {"line": line}
    items = [_item(e) for e in ok]
    count = f"{len(ok)} note{'' if len(ok) == 1 else 's'}"
    if len(ok) == 1:  # the note is named by its title, never "1 note about “Car”" (B24)
        count, which = "the note", f"“{note_title(ok[0].content, size=48)}”"
    steps, label = _tag_or_move_steps(session, parsed, ok, intent, f"{count} {which}")
    if not ok:
        return {"line": summarise_done([], skipped)}
    return {
        "line": _confirm(label) + commands_targets.names_said(ok, note_title) + (f" {not_done(skipped)}" if skipped else ""),
        "card": _card(label, steps, skipped, items),
    }


def _plan_new_note(session: Session, parsed: dict) -> dict:
    if parsed.get("no_subject"):
        return {"line": "What should the note say? Send it as “make a note: …” and I'll save it."}
    into = task_acts.plan_into_list(session, parsed, _card) if parsed.get("checklist") else None
    if into is not None:
        return into
    steps = [{"name": "create_note", "arguments": _note_arguments(session, parsed)}]
    #: A named note ("called X with Y") has a title line and a body: said as
    #: `“X”: Y`, never with the line break in the sentence.
    args = steps[0]["arguments"]
    title, _, body = args["content"].partition("\n")
    title = title.lstrip("# ")
    #: An empty checklist line is not words to say (L194); read line by line, not one `(...\s+...)+` regex (CodeQL 2612).
    body = "" if body.strip() and all(" ".join(ln.split()) in {"- [ ]", "* [ ]", "+ [ ]"} for ln in body.strip().splitlines()) else body
    label = f"Make a new note “{_clip(title, 50)}”: {_clip(body.strip(), 50)}" if body.strip() else f"Make a new note: “{_clip(title, 80)}”"
    label += (f" in {args['category']}" if args.get("category") else "") + (", tagged " + " ".join(f"#{t}" for t in args["tags"]) if args.get("tags") else "")
    card = _card(label, steps)
    if _has_note_saying(session, args["content"]):
        return _add_another(f"a note “{_clip(title, 60)}”", card)
    return {"line": f"{label}.", "card": card}


def _plan_meeting(parsed: dict) -> dict:
    title = parsed.get("title") or ""
    steps = [{"name": "start_meeting", "arguments": {"title": title}}]
    named = f" “{title}”" if title else ""
    return {
        "line": f"Start a meeting{named}.",
        "card": _card(f"Start a meeting{named}", steps),
    }


def _lacking_tags(ok: list, parsed: dict, which: str, intent: str) -> tuple[list, str]:
    """(the notes to act on, "") with a tag act's already tagged ones left out; ([], the line) when all are."""
    from tessellate.entry import manager

    if intent != "tag" or not ok:
        return ok, ""
    tags = parsed["tags"]
    adds = {t.casefold() for t in tags}
    lacking = [e for e in ok if adds - {t.casefold() for t in manager.entry_tags(e)}]
    if lacking:
        return lacking, ""
    already = "That note is" if len(ok) == 1 else f"All {len(ok)} notes {which} are"
    return [], f"{already} already tagged {' '.join(f'#{t}' for t in tags)}, so there is nothing to tag."


def _no_untag(parsed: dict, which: str, named: str, had: list) -> str:
    """Why there is nothing to untag, or ""."""
    every = parsed.get("every_tag")
    if not (parsed["tags"] or every):
        return f"Which tag should come off the note {which}? Say it again with the tag, like: untag the {parsed.get('about') or 'boiler'} note finance."
    return "" if had else f"No note {which} {'has a tag' if every else f'is tagged {named}'}, so there is nothing to take off."


def _having(ok: list, tags: list[str], every: bool) -> list:
    """The notes an untag changes: those with one of the tags, or with any tag at all for `every`."""
    from tessellate.entry import manager

    wanted = {t.casefold() for t in tags}
    return [e for e in ok if (held := {t.casefold() for t in manager.entry_tags(e)}) and (every or wanted & held)]


def _plan_untag(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    from tessellate.entry import manager

    entries, which = _which(parsed, session, note_ids)
    ok, skipped = _split_allowed(entries)
    if not ok:
        return {"line": f"I found no note {which} to take the tag off." if not skipped else summarise_done([], skipped)}
    every = bool(parsed.get("every_tag"))
    named = "every tag" if every else " ".join(f"#{t}" for t in parsed["tags"])
    had = _having(ok, parsed["tags"], every)
    if line := _no_untag(parsed, which, named, had):
        return {"line": line}
    of = f" of the {len(ok)}" if len(had) < len(ok) else ""
    label = f"Take {named} off {len(had)} note{'' if len(had) == 1 else 's'}{of} {which}"
    remove = sorted({t for e in had for t in manager.entry_tags(e)}) if every else parsed["tags"]
    steps = [{"name": "tag_note", "arguments": {"note_ids": [e.id for e in had], "remove": remove}}]
    return {"line": _confirm(label), "card": _card(label, steps, skipped, [_item(e) for e in had])}


def _already_there(session: Session, parsed: dict, note_ids: list[int] | None) -> str:
    """"Oat milk is already on your Shopping list." when the line to add is an open item of that note (R9-12), else ""."""
    entry = _resolve_one(session, parsed.get("about"), note_ids, bool(parsed.get("these")), parsed.get("note_id"))[0]
    if entry is None or not act_steps.already_open(entry.content or "", parsed["content"]):
        return ""
    return f"{parsed['content'].rstrip('.')} is already on your {note_title(entry.content, size=48)}."


def plan(session: Session, parsed: dict, note_ids: list[int] | None = None) -> dict:
    """What the command would do: {"line", "card"?, "tool"?}. Writes nothing."""
    if parsed["intent"] == "rename" and parsed.get("alts"):
        #: A split whose old name is a note's whole title wins ("rename Trip to Spain to Trip to Portugal"), else the longest that matches by words.
        exact = lambda about: any(note_title(n.content, size=200).lower() == about.lower() for n in _notes_about(session, about, False))  # noqa: E731
        picked = object_acts.pick_note_split(parsed, exact)
        parsed = picked if picked is not parsed else object_acts.pick_note_split(parsed, lambda about: bool(_notes_about(session, about, False)))
    said = _already_there(session, parsed, note_ids) if parsed["intent"] == "append" else ""
    if said:
        return {"line": said}
    planned = _plan_set(session, parsed, note_ids) if parsed.get("set") else _plan_intent(session, parsed, note_ids)
    planned = _limits_read(session, parsed, planned)
    card = planned.get("card")
    if card and planned.get("line") in (card["label"], f"{card['label']}."):
        #: The owner's order (2026-11-10): no act runs at once. A plan that says only
        #: its label is a card that waits for Confirm or a typed yes, said as one.
        planned["line"] = _confirm(card["label"])
    if parsed.get("leftover") and planned.get("card"):
        #: A second request on the end of a rename is said back, neither carried out nor dropped.
        planned = {**planned, "line": f"{planned['line']} Then say “{parsed['leftover']}” and I will plan that next."}
    return planned


def _limits_read(session: Session, parsed: dict, planned: dict) -> dict:
    """The plan, or the question back where the sentence limits it in words no reader took ("the gym note but only if it
    is old"): whichever reader drew the card, a limit is never dropped (L-chat-7401)."""
    if parsed.get("limited"):
        return _limit_of_no_note(parsed["limited"], planned)
    items = (planned.get("card") or {}).get("items")
    if items and parsed.get("counted") and len(items) != parsed["counted"][1]:
        return {"line": set_limits.wrong_count(*parsed["counted"], items)}
    #: `table_sets` has read its own limits, and asked about the ones it could not.
    its_own = parsed.get("set") == "described" and not planned.get("by_older")
    if its_own or not planned.get("card") or parsed["intent"] not in _NARROWED_INTENTS:
        return planned
    left = parsed.get("dropped") or _limit_in_words(session, parsed, planned["card"]["items"])
    return {"line": set_limits.asks(left)} if left else planned


def _limit_in_words(session: Session, parsed: dict, items: list[str]) -> str:
    """The first limit left in what the act is on, where it goes or its tags, less the names of notes and places there are."""
    said = [n for n in (parsed.get("category"), *(parsed.get("tags") or ())) if n]
    names = [item.strip("“”") for item in items] + [n for n in said if _held_name(session, n)]
    words = [w for w in (parsed.get("about"), parsed.get("space"), *said) if w]
    return next((w for one in words if (w := set_limits.first(one, names))), "")


_MANY = re.compile(r"\b(?:reminders|tasks|to-?dos|all|every|everything)\b", re.I)


def _limit_of_no_note(text: str, planned: dict) -> dict:
    """The same for a reminder, a task, a goal: a limit that is in no name on the card is asked about."""
    card = planned.get("card") or {}
    names = [n.strip("“”") for n in card.get("items") or ()] + re.findall(r"“([^”]+)”", card.get("label") or "")
    left = set_limits.in_sentence(text, names)
    return {"line": set_limits.asks(left, "Name each one it is for, or leave that part off.")} if left and (card or _MANY.search(text)) else planned


def _held_name(session: Session, name: str) -> bool:
    """Whether a category or a tag is called that already."""
    from tessellate.entry import manager
    from tessellate.repo import run_data

    held = {t.casefold() for _, tags in run_data.open_note_tags(session) for t in manager.tags_from_json(tags)}
    return bool(_existing_category(session, name)) or name.casefold() in held


def _plan_set(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    """An act on many things at once: the notes a phrase describes, else a set of its own (`set_acts`)."""
    if parsed["set"] != "described":
        return set_acts.plan(session, parsed, _parity_helpers(), _now_for_plan())
    planned = table_sets.plan(session, parsed, _parity_helpers(), _now_for_plan())
    if planned is None:
        planned = table_sets.older_or_not(parsed, _plan_intent(session, parsed["older"], note_ids) if parsed["older"] else None)
        planned = {**planned, "by_older": True}
    return planned


def _plan_intent(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    intent = parsed["intent"]
    if parsed.get("task") and parsed.get("asked"):
        into_note = _task_into_note(session, parsed, note_ids)
        if into_note is not None:
            return into_note
    if intent in _REMINDER_PLANS:
        return _REMINDER_PLANS[intent](session, parsed, note_ids)
    if intent in ("complete", "uncomplete", "cancel", "snooze", "reschedule"):
        return _plan_task(session, parsed)
    if intent == "new_note":
        return _plan_new_note(session, parsed)
    if intent == "meeting":
        return _plan_meeting(parsed)
    if intent in ("tag", "move"):
        return _plan_tag_or_move(session, parsed, note_ids, intent)
    if intent in _OBJECT_INTENTS:
        return _plan_object(session, parsed, note_ids)
    if _deletes_all(parsed):
        return _plan_delete_all(session, parsed["about"])
    if intent in ("delete", "pin", "unpin", "rename", "append", "link", "unlink"):
        return _plan_one(session, parsed, note_ids)
    if intent == "untag":
        return _plan_untag(session, parsed, note_ids)
    if intent == "navigate":
        return _plan_navigate(parsed)
    if intent in READ_INTENTS:
        return _plan_read(session, parsed)
    raise ValueError(intent)


_OBJECT_INTENTS = frozenset({"rename_tag", "rename_category", "create_category", "restore", "set_name"}) | open_acts.INTENTS | act_registry.SENTENCE_INTENTS | surface_acts.INTENTS | goal_acts.INTENTS | rename_acts.INTENTS | reminder_sets.INTENTS | doc_acts.INTENTS | fact_acts.INTENTS | library_acts.INTENTS | act_registry.BOARD_INTENTS | chat_acts.INTENTS | contact_acts.INTENTS | template_acts.INTENTS | app_acts.INTENTS | topic_acts.INTENTS | told_facts.INTENTS | told_done.INTENTS


def _plan_object(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    """The acts on a kind of thing (a tag, a category, a note's text): `object_acts` and `parity_acts`."""
    if parsed["intent"] in open_acts.INTENTS:
        return open_acts.plan(session, parsed)
    if parsed["intent"] in act_registry.BOARD_INTENTS | app_acts.INTENTS:
        return (app_acts if parsed["intent"] in app_acts.INTENTS else board_acts).plan(session, parsed, _parity_helpers())
    if owner := next((m for m in (chat_acts, contact_acts, goal_acts, topic_acts, rename_acts, reminder_sets, fact_acts, told_facts, told_done) if parsed["intent"] in m.INTENTS), None):
        return owner.plan(session, parsed, _parity_helpers())
    if parsed["intent"] in template_acts.INTENTS:
        return template_acts.plan(parsed, _parity_helpers())
    if parsed["intent"] in doc_acts.INTENTS:
        return doc_acts.plan(session, parsed, _parity_helpers())
    if parsed["intent"] in library_acts.INTENTS:
        return library_acts.plan(session, parsed, note_ids, _parity_helpers())
    if parsed["intent"] in surface_acts.INTENTS:
        return surface_acts.plan(session, parsed, note_ids, _parity_helpers())
    if parsed["intent"] in act_registry.SENTENCE_INTENTS:
        return parity_acts.plan(session, parsed, note_ids, _parity_helpers(), _now_for_plan())
    return object_acts.plan(session, parsed, object_acts.Helpers(_card, _confirm, _item, note_title, summarise_done))


def _now_for_plan() -> datetime:
    from tessellate.core import deps
    from tessellate.core.config import user_now

    return user_now(deps.get_config()).replace(tzinfo=None)


def _parity_helpers() -> dict:
    """What `parity_acts` borrows: the card, the Confirm line, the note helpers and the time words."""
    return {"card": _card, "confirm": _confirm, "item": _item, "note_title": note_title, "summarise_done": summarise_done, "clip": _clip, "today": lambda: _now_for_plan().date(),
            "plan": plan, "resolve_one": _resolve_one, "notes_about": _notes_about, "split_allowed": _split_allowed, "attached": _attached, "words": _content_words, "existing_category": _existing_category, "now": _now_for_plan, "note_title_of": lambda note: note_title(note.content, size=48), "when_words": lambda due, now: reminder_when(due, now, False)}


def _voice() -> str:
    """The composer's voice, the `composer_voice` preference (decision 72)."""
    try:
        from tessellate.core import deps

        value = deps.get_config().get_preference("composer_voice", "natural")
    except Exception:  # noqa: BLE001  # no preference is the default voice
        logging.getLogger(__name__).debug("_voice: no preference is the default voice", exc_info=True)
        return "natural"
    return "professional" if value in ("professional", "plain") else "natural"


def _confirm(label: str) -> str:
    """"Move the note “Gym plan” to the bin. Confirm to do it.", one of eight."""
    from tessellate.ai import composer_replies

    return _said(composer_replies.act_line(composer_replies.CONFIRM, _voice(), tuple(_LAST), label=label))


#: Names the act it starts ("set a reminder"): an Ask turn runs it in place now (L-chat-392), so this line is all that says which act it is (INBOX 1668).
_ASK_WHAT_AND_WHEN = act_registry.ASK_WHAT_AND_WHEN


def ask_when_for(parsed: dict) -> str:
    """The one question a reminder with no time asks: when, or which day
    for a day that does not exist (audit 1028 E26)."""
    if parsed.get("ask"):
        return parsed["ask"]
    if parsed.get("unreadable"):
        return f"{parsed['unreadable']}. When should I remind you?"
    if not (parsed.get("said") or parsed.get("text")):
        return _ASK_WHAT_AND_WHEN
    return ask_when(parsed.get("said") or parsed["text"], thing=bool(parsed.get("thing")))


#: A task said as a thing, not a doing ("don't let me forget the bins"):
#: reminded about, never "remind you to the bins" (INBOX 1459).
_THING = lazy_compile(r"^(?:the|my|a|an|your|our|his|her|their|this|that|these|those)\b", re.I)


def ask_when(said: str, thing: bool = False) -> str:
    """"When should I remind you to call the dentist?", one of four."""
    from tessellate.ai import composer_replies, realise

    #: Said back to the person: "do my tax return" is "do your tax return".
    said = realise.shift_person(said.rstrip("."))
    line = composer_replies.act_line(composer_replies.ASK_WHEN, _voice(), tuple(_LAST), said=said)
    if thing or _THING.match(said):
        line = line.replace(f" to {said}", f" about {said}")
    return _said(line)


def _which_note(about: str) -> str:
    from tessellate.ai import composer_replies

    return _said(composer_replies.act_line(composer_replies.WHICH_NOTE, _voice(), tuple(_LAST), about=about))


#: The last act lines said in this process, so the next opens unlike them
#: (`phrasing.choose`); an act's line is not in the chat history it reads.
_LAST: deque[str] = deque(maxlen=3)


def _said(line: str) -> str:
    _LAST.append(line)
    return line


def _the_titled(found: list, about: str) -> object | None:
    """The one note whose title is what was named: exactly, else the only one it starts. A title that is
    exactly the name wins over longer titles that start the same way: "pin the Gym note" with "Gym plan"
    beside it (audit D2)."""
    said = about.strip().lower()
    titles = [(e, note_title(e.content, size=48).strip().lower()) for e in found]
    for same in (lambda t: t == said, lambda t: t.startswith(said)):
        hit = [e for e, t in titles if same(t)]
        if len(hit) == 1:
            return hit[0]
    return None


def _title_holds(entry, about: str) -> bool:  # noqa: ANN001
    """Whether the note's title carries every word of `about` (singular or plural)."""
    title = {w.rstrip("s") for w in re.findall(r"[\w'’-]+", note_title(entry.content, size=120).lower())}
    wanted = [w.rstrip("s") for w in re.findall(r"[\w'’-]+", about.lower())]
    return bool(wanted) and all(w in title for w in wanted)


def _resolve_one(session: Session, about: str | None, note_ids: list[int] | None, these: bool, number: int | None = None) -> tuple[object | None, str]:
    """The one note a single-note act names, or None and the question to ask
    (decision 24's shape: one question, the candidates named). `number`: the
    note was named by its number ("pin note 12"), looked up, not searched."""
    if number is not None:
        found_one = _attached(session, [number])
        return (found_one[0], "") if found_one else (None, f"I found no note numbered {number}.")
    if these:
        attached = _attached(session, note_ids)
        if len(attached) == 1:
            return attached[0], ""
        return None, _WHICH_NOTE + "delete the boiler note."
    found = _notes_about(session, about or "", single=False)
    if not found:
        return None, _which_note(about or "")
    if len(found) > 1:
        titled = _the_titled(found, about or "")
        if titled:
            return titled, ""
        names = " or ".join(f"“{note_title(e.content, size=48)}”" for e in found[:3])
        return None, f"Which note about “{about}”: {names}?"
    return found[0], ""


def _deletes_all(parsed: dict) -> bool:
    """"delete all notes about Z" or "delete my Z notes": plural, by subject."""
    return parsed["intent"] == "delete" and bool(parsed.get("about")) and parsed.get("single") is False


def _plan_delete_all(session: Session, about: str) -> dict:
    """"delete all notes about Z": every match goes on the card, counted, so
    "all" is never quietly the one best match (audit 1028 E66)."""
    found = _notes_about(session, about, single=False)
    if not found:
        return {"line": _which_note(about)}
    ok, skipped = _split_allowed(found)
    if not ok:
        return {"line": summarise_done([], skipped)}
    steps = [{"name": "delete_note", "arguments": {"note_id": e.id}} for e in ok]
    if len(ok) == 1:
        label = f"Move the only note about “{about}”, “{note_title(ok[0].content, size=48)}”, to the bin"
    else:
        label = f"Move the {len(ok)} notes about “{about}” to the bin"
    return {"line": _confirm(label), "card": _card(label, steps, skipped, [_item(e) for e in ok])}


def _one_steps(session: Session, intent: str, parsed: dict, entry, name: str) -> dict:  # noqa: ANN001
    """`{"steps", "label"}` for one named note's act, or `{"line"}` when the other note is not found."""
    if intent == "delete":
        steps = [{"name": "delete_note", "arguments": {"note_id": entry.id}}]
        label = f"Move the note {name} to the bin"
    elif intent in ("pin", "unpin"):
        steps = [{"name": "pin_note", "arguments": {"note_id": entry.id, "pinned": intent == "pin"}}]
        #: The noun the app shows: its menu says "Add to Favourites" (audit 1031 C41).
        label = f"Add the note {name} to Favourites" if intent == "pin" else f"Take the note {name} out of Favourites"
    elif intent == "rename":
        new_content = act_steps.retitled(entry.content or "", parsed["title"])
        steps = [act_steps.locked_edit(entry.id, entry.content, new_content)]
        label = f"Rename the note {name} to “{parsed['title']}”"
    elif intent == "append":
        new_content = act_steps.appended(entry.content or "", parsed["content"])
        steps = [act_steps.locked_edit(entry.id, entry.content, new_content)]
        label = f"Add “{_clip(parsed['content'], 80)}” to the end of {name}"
    else:
        other, question = _resolve_one(session, parsed.get("other"), None, False, parsed.get("other_id"))
        if other is None:
            return {"line": question}
        if other.id == entry.id:
            return {"line": "That names the same note twice. Which two notes do you mean?"}
        tool = "link_notes" if intent == "link" else "unlink_notes"
        steps = [{"name": tool, "arguments": {"note_id": entry.id, "other_note_id": other.id}}]
        label = f"{'Link' if intent == 'link' else 'Unlink'} {name} {'and' if intent == 'link' else 'from'} “{note_title(other.content, size=48)}”"
    return {"steps": steps, "label": label}


def _plan_one(session: Session, parsed: dict, note_ids: list[int] | None) -> dict:
    """Delete, pin, rename, add to, link: one note, named or attached."""
    intent = parsed["intent"]
    if intent == "append" and (listed := goal_acts.append_to_list(session, parsed, _parity_helpers())):
        return listed
    entry, question = _resolve_one(session, parsed.get("about"), note_ids, bool(parsed.get("these")), parsed.get("note_id"))
    if entry is None and intent == "append":
        entry, question = _the_list_note(session, parsed, note_ids, question)
        if entry is None:
            return _new_list_offer(session, parsed) or {"line": question}
    if entry is None:
        return {"line": question}
    ok, skipped = _split_allowed([entry])
    if not ok:
        return {"line": summarise_done([], skipped)}
    name = f"“{note_title(entry.content, size=48)}”"
    if intent == "delete" and parsed.get("bare") and not _title_holds(entry, parsed.get("about") or ""):
        #: "remove milk" after a shopping list names a thing on the list, not the note that holds the word (F3).
        return {"line": f"“{parsed.get('about')}” is not the name of a note, but {name} holds it. To bin that note, say: delete the {note_title(entry.content, size=48)} note."}
    built = _one_steps(session, intent, parsed, entry, name)
    if "line" in built:
        return built
    steps, label = built["steps"], built["label"]
    card = _card(label, steps, skipped, [_item(entry)])
    if intent in CONFIRM_INTENTS:
        return {"line": _confirm(label), "card": card}
    return {"line": label, "card": card}


#: A place a thing is added to that reads as a list the person keeps ("the packing list", "my groceries").
_LIST_NAME = lazy_compile(r"^(?:my |the |our )?(?P<name>[a-z][a-z' -]{1,40}? list|groceries|shopping)$", re.I)


def _the_list_note(session: Session, parsed: dict, note_ids: list[int] | None, question: str) -> tuple:
    """"the shopping list" is the note called Shopping: the add finds it by its name without "list"."""
    listed = _LIST_NAME.match((parsed.get("about") or "").strip())
    bare = re.sub(r"\s+list$", "", listed.group("name"), flags=re.I) if listed else ""
    if not bare or bare.lower() == listed.group("name").lower() or not _notes_about(session, bare, False):
        return None, question
    found, question = _resolve_one(session, bare, note_ids, False, parsed.get("note_id"))
    return (found, question) if found is None or _title_holds(found, bare) else (None, question)  # a body word is not a name


def _new_list_offer(session: Session, parsed: dict) -> dict | None:
    """One rule for every list add (the owner's Q6): it asks first. "add milk to the shopping list" with no such
    note offers to make that note with the item on it, as a missing to-do note does (`task_acts.plan_task_line`);
    None when the place is no list or some note answers to it (the question of which one stands)."""
    listed = _LIST_NAME.match((parsed.get("about") or "").strip())
    if not listed or _notes_about(session, parsed["about"], False):
        return None
    title = _cap(listed.group("name").strip())
    item = _cap(str(parsed.get("content") or "").strip())
    if not item:
        return None
    label = f"Make a note “{title}” with “{item}” on it"
    return {"line": f"You have no {title.lower()} note yet. {_confirm(label)}", "card": _card(label, [{"name": "create_note", "arguments": {"content": f"# {title}\n\n- [ ] {item}"}}])}


def _item(entry) -> str:  # noqa: ANN001
    """A note as a card item or a line says it: its title, never its id (audit 1028 E64)."""
    return note_title(entry.content, size=48) or "Untitled note"


def _read_numbered(session: Session, parsed: dict) -> tuple | str:
    """("get_note", its arguments, its result, the line) for a note named by its number, or the line that says it is not there."""
    from tessellate.ai import tools

    result = tools.execute_tool(session, "get_note", {"note_id": parsed["note_id"]})
    if "error" in result:
        return "I could not open that note: it does not exist, or it is private."
    title = note_title(str(result.get("content") or ""), size=60) or "that note"
    line = f"Here is “{title}”. Open it from the row below."
    if parsed["intent"] == "summarise":  # a numbered note is summarised from its own text, never searched for by its number (L-chat-29)
        body = " ".join(str(result.get("content") or "").split("\n", 1)[-1].split())
        line = f"“{title}” says: {_clip(body, 240)}" if body else f"“{title}” is empty."
    return "get_note", {"note_id": parsed["note_id"]}, result, line


def _plan_similar(session: Session, parsed: dict) -> dict:
    """"find notes similar to the boiler note": the agent's own `find_similar_notes` over the one note named (L-chat-29)."""
    from tessellate.ai import agent_policy, cards, tools

    entry, question = _resolve_one(session, parsed.get("about"), None, False, parsed.get("note_id"))
    if entry is None:
        return {"line": question}
    result = tools.execute_tool(session, "find_similar_notes", {"note_id": entry.id})
    title = note_title(entry.content, size=60)
    if "error" in result or not result.get("similar"):
        return {"line": f"I found no note similar to “{title}”."}
    found = result["similar"]
    names = ", ".join(f"“{note_title(str(n.get('content') or n.get('title') or ''), size=40)}”" for n in found[:5])
    event = {"type": "tool", "name": "find_similar_notes", "arguments": {"note_id": entry.id}, "label": result.get("label") or "find_similar_notes", "ok": True,
             "touched": agent_policy._touched_items(result), "cards": cards.result_cards("find_similar_notes", result)}
    return {"line": f"Notes close in meaning to “{title}”: {names}.", "tool": event}


def _clip(text: str, cap: int) -> str:
    return text if len(text) <= cap else text[: cap - 1].rstrip() + "…"


def _filed_notes(session: Session, filed: str) -> tuple | None:
    """("list_notes", its arguments, its result, the line) for the notes in
    the category `filed`, else tagged `filed`; None when neither holds any."""
    from tessellate.ai import tool_say, tools

    for key in ("category", "tag"):
        args = {key: filed, "limit": 8}
        result = tools.execute_tool(session, "list_notes", args)
        if isinstance(result, dict) and result.get("total_matching"):
            said = tool_say.say("list_notes", result, args)
            return "list_notes", {key: filed}, result, f"{said['lead']}\n\n{said['body']}"
    return None


def _search_subject(session: Session, tools, about: str) -> dict:  # noqa: ANN001  # the module, imported late by the caller
    """The search for `about`; a subject's name no note says is searched as its unit codes (L-chat-3670)."""
    from tessellate.ai import glossary
    from tessellate.repo import chat_pool as chat_pool_repo

    def search(query: str) -> dict:
        return tools.execute_tool(session, "search_notes", {"query": query, "limit": 8})

    result = search(about)
    if result.get("notes") and result.get("search_mode") != "recent":
        return result
    codes = glossary.units_asked(about, glossary.learn_units(chat_pool_repo.live_texts(session)))
    hits = [r for r in map(search, codes.split()) if r.get("notes") and r.get("search_mode") != "recent"]
    if not hits:
        return result
    notes = list({n["id"]: n for r in hits for n in r["notes"]}.values())
    return {**hits[0], "notes": notes[:8], "found": len(notes)}


def _plan_read(session: Session, parsed: dict) -> dict:
    """Find or open: run the agent's own search and hand back its tool event."""
    from tessellate.ai import cards, tool_say, tools
    from tessellate.ai import agent_events, agent_policy

    if parsed["intent"] == "similar":
        return _plan_similar(session, parsed)
    if parsed.get("note_id") is not None:
        numbered = _read_numbered(session, parsed)
        if isinstance(numbered, str):
            return {"line": numbered}
        name, args, result, line = numbered
    elif parsed.get("filed") and (listed := _filed_notes(session, parsed["filed"])):
        name, args, result, line = listed
    else:
        about = parsed["about"]
        result = _search_subject(session, tools, about)
        if "error" in result or not result.get("notes"):
            return {"line": f"I found no note about “{about}”.", "missed": True}
        if parsed["intent"] == "open":
            result = {**result, "notes": result["notes"][:1]}
        name, args = "search_notes", {"query": about}
        said = tool_say.say("search_notes", result, {"query": about})
        #: An exact title is the note itself, not the closest one (F13 c, 1110): "open it" after Kyoto ideas.
        exact = bool(result["notes"]) and note_title(str(result["notes"][0].get("content") or ""), size=60).lower() == about.strip().lower()
        line = (
            f"{'Here it is:' if exact else f'The closest note about “{about}” is'} {said['body'].lstrip('- ').strip()}"
            if parsed["intent"] == "open"
            else f"{said['lead']}\n\n{said['body']}"
        )
    result = tool_say.as_told(result, args)
    event = {
        "type": "tool",
        "name": name,
        "arguments": args,
        "label": result.get("label") or name,
        "ok": True,
        "touched": agent_policy._touched_items(result),
        "read": agent_events.rows_read(name, result),
        "cards": cards.result_cards(name, result),
    }
    return {"line": line, "tool": event, "missed": result.get("search_mode") == "recent"}


# --- run -----------------------------------------------------------------------


def _start_meeting(session: Session, args: dict) -> dict:
    from tessellate.core import deps
    from tessellate.core.config import user_now
    from fastapi import HTTPException

    from tessellate.entry import capture, meetings, private_space

    now = user_now(deps.get_config())
    body = meetings.MeetingCreate(title=str(args.get("title") or "")[:200], when=now.strftime("%Y-%m-%dT%H:%M"))
    try:
        out = capture.save(session, meetings.as_note(body)).entry
    except private_space.NeedsKey as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "id": out.id,
        "title": str(args.get("title") or ""),
        "open": {"kind": "meeting", "id": out.id},
        "undo": {"tool": "delete_note", "arguments": {"note_id": out.id}},
    }


def _step_undo(name: str, args: dict, result: dict):  # noqa: ANN202
    """The step that reverses one that ran: the tool's own, or the one this
    module knows for a reminder, a completed task and a link."""
    step_undo = result.get("undo")
    if name == "set_reminder" and result.get("id") is not None and not result.get("existing"):
        step_undo = {"tool": "delete_reminder", "arguments": {"reminder_id": result["id"]}}
    if name == "add_event" and result.get("id") is not None:
        step_undo = {"tool": "delete_reminder", "arguments": {"reminder_id": result["id"]}}
    if name == "complete_reminder" and not step_undo:  # a repeating one brings its own
        step_undo = task_acts.undo_step(name, args)
    if name == "save_user_preference" and (result.get("proposal") or {}).get("id") is not None:
        step_undo = {"tool": "drop_preference", "arguments": {"id": result["proposal"]["id"]}}
    if not step_undo and (own := board_acts.undo_for(name, args, result)):
        step_undo = own
    if name == "link_notes" and not step_undo:
        step_undo = {"tool": "unlink_notes", "arguments": {"note_id": args.get("note_id"), "other_note_id": args.get("other_note_id")}}
    return step_undo


def failure_reason(error: str) -> str:
    """The skip reason a tool's refusal stands for."""
    if "is private" in error:
        return "private"
    return "stale" if "changed since" in error else "failed"


def _run_one(session: Session, name: str, args: dict, tools) -> dict:  # noqa: ANN001
    """One step's result: the composer's own steps first, then the tool table."""
    if name == "start_meeting":
        return _start_meeting(session, args)
    if name in task_acts.OWN_STEPS:
        return task_acts.run_step(session, name, args)
    if name in board_acts.OWN_STEPS | app_acts.OWN_STEPS | topic_acts.OWN_STEPS:
        return next(m for m in (app_acts, topic_acts, board_acts) if name in m.OWN_STEPS).run_step(session, name, args)
    if name in reminder_sets.OWN_STEPS:
        return reminder_sets.run_step(session, args)
    if name in rename_acts.OWN_STEPS:
        return rename_acts.run_step(session, name, args)
    if name in template_acts.OWN_STEPS:
        return template_acts.run_step(name, args)
    if name in ("set_theme", "restore_document", "drop_preference"):
        return surface_acts.run_step(session, name, args)
    if name == "set_display_name":
        from tessellate.core import deps

        return address.run_step(deps.get_config(), args)
    if name in ("rename_tag", "rename_category", "restore_note", "delete_tag") and (refusal := object_acts.guard(session, name, args)):
        return {"error": refusal}
    return tools.execute_tool(session, name, args)


def _undo_steps(step_undo) -> list[dict]:  # noqa: ANN001
    """The undo steps one confirmed step left: a batch's own steps, else the one."""
    if not isinstance(step_undo, dict):
        return []
    return step_undo["steps"] if step_undo.get("tool") == "batch" else [step_undo]


def run(session: Session, steps: list[dict], skipped: list[dict] | None = None, say=None) -> dict:  # noqa: ANN001
    """Run a confirmed card's steps: {"summary", "undo", "open"?, "ok"}.

    Every step is tried even when one fails, and each failure is a `not_done` entry
    in the line rather than a stop: a person who confirmed tagging five notes
    gets the four that could be tagged and is told about the fifth.
    """
    from tessellate.ai import tools

    done: list[tuple[str, dict, dict]] = []
    failed: list[dict] = list(skipped or [])
    undo: list[dict] = []
    opened = None
    held = undo_dates.before(session, steps)
    for step in steps:
        name = str(step.get("name") or "")
        args = dict(step.get("arguments") or {})
        if name not in RUNNABLE:
            failed.append({"id": None, "reason": "failed"})
            continue
        name, args = act_steps.settle_step(session, name, act_steps.with_made(args, done))
        result = _run_one(session, name, args, tools)
        if "error" in result:
            reason = failure_reason(str(result["error"]))
            failed.append({"id": args.get("note_id"), "reason": reason, "said": result.get("said")})
            continue
        done.append((name, args, result))
        undo.extend(_undo_steps(act_steps.lock_undo(session, name, args, _step_undo(name, args, result))))
        opened = result.get("open") or open_acts.open_target(name, result) or opened
    undo_dates.after(session, held, undo)
    summary = summarise_done(table_sets.done_labels(done), failed, say)
    summary = library_acts.with_readbacks(session, summary, done)
    out = {
        "ok": bool(done),
        "summary": summary,
        "label": summary,
        "undo": [{"name": u["tool"], "arguments": u.get("arguments") or {}} for u in undo if u.get("tool")],
    }
    if opened:
        out["open"] = opened
    return out


act_registry.READER = read  # for the composer (act_registry.READER)


#: Names other modules and tests read through this one (a re-export is not an unused import).
__all__ = ['VERBS', '_ahead', '_clock', '_how_soon', '_when_words', 'reminder_when']
