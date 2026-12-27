"""Split out of `chat_service.py` so that file stays under its size line: the composed (no-model) answer: digest, compose, grounding event, next step and the missed and asked-back branches.

Moved whole, behaviour unchanged. Names tests patch on `chat_service` are
read back through `_cs()` at call time so the patch still takes effect.
"""
from __future__ import annotations

import re
import sys
import logging


from tessellate.ai import composer_general, composer_money, composer, composer_unplaced, composer_aware, composer_digest, composer_digest_sentences, composer_extra, composer_suggest, composer_tone, composer_web, personal
from tessellate.ai import app_howto, ask_chips, composer_dialogue, feature_link, grounding, guide_outside, persona_answer, persona_jobs, persona_vary, realise, said_where
from tessellate.ai import (
    validate,
)
from tessellate.api import chat_by_name, chat_chips, chat_general, chat_items, chat_nearest, chat_people, chat_pool, chat_recent, chat_pick
from tessellate.api import chat_service_any, chat_service_walk, chat_web, onebox
from tessellate.api.chat_meta import lean_row, meta_event
from tessellate.core import deps
from tessellate.entry import task_lines
from tessellate.repo import chat_pool as chat_pool_repo
from tessellate.core.config import user_now
from tessellate.api.chat_request import _StreamRequest, _resolve_mode
from tessellate.api.chat_web import _can_start_searxng, _offer_events, _search_service, _web_allowed, _web_chip, _web_pref_on
from tessellate.api.chat_cited import _cited_bodies, _cited_titles, _first_cited_has_list, _linked_unless_walk, _name_documents
from tessellate.api.chat_said import _says_cannot, _ROWS_KEPT, _asked_before, _awareness, _current_notes, _older_dates, _newest_titles, _open_note_answer, _remember_rows, _reply_seed, _row_source, _rows_key, _search_footer, _suggest_events, _with_words_only
from tessellate.api.chat_turn import _composed_support, _frame_events, _not_again, _with_frame, _insight_level, _insight_memory, _may_digest, _verdicts

from tessellate.api.chat_service_assist import _composer_embed, _composer_style, _composer_voice, _persona_voice, _web_answer, _web_events
from tessellate.api.chat_service_offline import _changed_line, _unplaced_events, _with_lapsed, _with_older


def _cs():  # noqa: ANN202
    """`chat_service` read at call time, from `sys.modules` (it imports this module, so no import statement points back)."""
    return sys.modules["tessellate.api.chat_service"]



def _digest_for(req: _StreamRequest, prepared: dict, follow, current: list, restated: bool, today):  # noqa: ANN001, ANN202
    """The answer a person would give (decision 70, INBOX 812: "I may as well
    just read the notes I made on the right"): a count and a span, the facts
    under labels, what is missing, one offer. A follow-on, a "newest notes"
    turn or a sum keeps the composer's."""
    #: "where do I live", "what's my sister's name", "what do you know
    #: about me": what the notebook says of its writer (`ai/personal.py`),
    #: read from every note, not only the ones the search found.
    digest = None if follow else personal.answer(req.question, lambda: personal.notes_of(req.session), today)
    if digest is not None or (follow and not restated) or not _may_digest(prepared, req.question):
        return digest
    ask = lambda pool: composer.offered(composer_digest.answer(  # noqa: E731
        chat_pool._as_unit(req.session, follow.question if restated else req.question), pool, today=today,
        #: A retry rewords the answer (INBOX 1466) and, over one note, reads the others (L93).
        voice=_cs()._answer_voice(), turn=len(req.history or []) + req.body.attempt,
        insight=_insight_level(), learned=_insight_memory(req.session), known=_verdicts(req.session),
    ), req.question, framed=bool(req.history))
    try:
        return composer.retried(ask(current), current, ask, req.body.attempt)
    except Exception:  # noqa: BLE001  # the composer's answer stands
        logging.getLogger("tessellate.chat").exception("chat: the digest failed")
        return None


def _told_sources(req: _StreamRequest, current: list, today) -> str:  # noqa: ANN001
    """The sentences the earlier answers drew on, as the notes wrote them,
    found by where they sit in the notes (composer work list 4). An answer
    that put a sentence in its own words ("the week of 13 July" for "this
    week") is not found in its text, so "tell me more" quoted it again; its
    grounding rows say which sentence it was. The earlier questions are
    answered again over the same notes for their rows only."""
    by_id = {n.get("source_id", n.get("id")): str(n.get("content") or "") for n in current}
    told: list[str] = []
    for question in _asked_before(req):
        for row in _earlier_rows(question, current, today):
            told.extend(_row_source(by_id, part) for part in [row, *(row.get("parts") or [])])
    return "\n".join(t for t in told if t)


def _earlier_rows(question: str, current: list, today) -> list:  # noqa: ANN001
    """The grounding rows an earlier question's answer would have: the ones
    that answer wrote when it is remembered, else the question answered again."""
    key = _rows_key(question, current, today)
    held = _ROWS_KEPT.get(key)
    if held is not None:
        return held
    try:
        result = composer_digest.answer(question, current, today=today, voice=_cs()._answer_voice()) or composer.compose(
            question, current, today=today, voice=_composer_voice(), style=_composer_style(), now=user_now(deps.get_config()).replace(tzinfo=None)
        )
    except Exception:  # noqa: BLE001  # the words of the earlier answers still stand
        logging.getLogger("tessellate.chat").exception("chat: an earlier question could not be answered again for its sources")
        return []
    _remember_rows(question, current, today, result)
    return result.get("grounding") or []


def _compose_for(req: _StreamRequest, prepared: dict, follow, current: list, today) -> dict:  # noqa: ANN001
    """The composed answer; with a model running it picks among numbered readings (decision 45)."""
    one = lambda pool: _compose_over(req, prepared, follow, pool, today)  # noqa: E731
    #: The draft shown while the model wakes asks it nothing.
    return one(current) if prepared.get("drafting") else chat_pick.settle(req, one(current), current, one)


def _compose_over(req: _StreamRequest, prepared: dict, follow, current: list, today) -> dict:  # noqa: ANN001
    #: The conversation's turn and salt word this answer; a retry rewords it and earlier words are not reused (decisions 34, 35).
    dialogue = composer.Dialogue.from_history(req.history)
    attempt = req.body.attempt
    return composer.compose(
        #: Read with the notes' unit code (L-chat-3670); the words shown, saved and sent to a model stay.
        chat_pool._as_unit(req.session, follow.question if follow else req.question),
        current,
        today=today,
        recent=str(prepared.get("search_mode") or "").endswith("recent"),
        embed=_composer_embed(),
        said="\n".join([follow.said, _told_sources(req, current, today)]) if follow and follow.kind == "more" else follow.said if follow else "",
        voice=_composer_voice(),
        register=_cs()._chat_voice(req),
        style=_composer_style(),
        #: The turn before's answer, so this one opens differently (INBOX 741).
        previous=str(req.history[-1].get("answer") or "") if req.history else "",
        now=user_now(deps.get_config()).replace(tzinfo=None),
        salt=f"{dialogue.salt}:{attempt}" if attempt else dialogue.salt,
        turn=len(req.history or []) + 1 + attempt,
        dialogue=dialogue,
        prefer=follow.prefer if follow else "",
        resolved=True, retry=attempt,
        #: Insights the person confirmed are said as their word; the
        #: ones they dismissed are not said (decision 60).
        learned=_insight_memory(req.session),
    )


def _path_walk(req: _StreamRequest, current: list, today) -> dict | None:  # noqa: ANN001
    """Trace's "Generate from path" with no model: the path's notes read in the
    order the route visits them (`note_ids`), not the order the instruction's
    words rank them (`ai/composer_walk.py`). Only for a request that says so."""
    steps = req.body.path_steps
    if steps is None or not req.body.note_ids:
        return None
    from tessellate.ai import composer_extra  # its front door (tests/test_composer_boundary.py)

    by_id = {n.get("id"): n for n in current}
    ordered = [by_id[i] for i in req.body.note_ids if i in by_id]
    return composer_extra.composer_walk.walk(ordered, steps, today=today)


def _composed_result(req: _StreamRequest, prepared: dict) -> tuple:
    """`_answered` with everybody known by every name they go by: "when is Gen's birthday" is Genevieve's note."""
    from tessellate.ai import composer_extra  # its front door (tests/test_composer_boundary.py)

    with composer_extra.composer_aliases.called(chat_people.groups(req.session, prepared.get("notes") or [])):
        return _answered(req, prepared)


def _unmarked(result: dict) -> None:
    """A task's "!high" is its chip, not its words (L-general-4703): the one point every composed answer passes."""
    result["text"] = task_lines.without_marks(str(result.get("text") or ""))
    for said in result.get("grounding") or []:
        said.update({k: task_lines.without_marks(v) for k, v in said.items() if isinstance(v, str)})


def _answered(req: _StreamRequest, prepared: dict) -> tuple:
    """The composer's result with the follow-on it answered, the notes it read
    and the older ones those replaced."""
    follow = prepared.get("follow_on")
    #: A follow-on that is a question in its own right ("and last month?") is answered like the first turn (B8); "tell me more" and corrections keep the composer's.
    restated = follow is not None and follow.kind in composer_dialogue._RESTATES
    today = user_now(deps.get_config()).date()
    #: O11: a newer note on the same thing is the current one.
    current, older = _current_notes(req, prepared["notes"])
    answer = lambda f, r: _path_walk(req, current, today) or _open_note_answer(req, f, current, today) or _digest_for(req, prepared, f, current, r, today) or _compose_for(req, prepared, f, current, today)  # noqa: E731
    result, follow = _not_again(answer, follow, restated, req)
    from tessellate.ai import composer_extra  # its front door (tests/test_composer_boundary.py)

    composer_extra.composer_realise_check.mend(result, current)
    _unmarked(result)
    _with_frame(result, follow, req, current, today)
    if follow is not None and follow.kind == "more" and not result.get("grounding"):
        #: Nothing left unsaid: say so, with how much there is (B8).
        result = composer_digest.all_said(follow.question, prepared["notes"], today=today, voice=_cs()._answer_voice()) or result
    if follow is None and result.get("grounding"):
        _remember_rows(req.question, current, today, result)
    #: A question the answer suggests ("ask me “...”") is a chip too (INBOX 1497).
    suggested = ask_chips.lift(str(result.get("text") or ""))
    if suggested:
        result["next"] = list(dict.fromkeys([*suggested, *(result.get("next") or [])]))
    result["next"] = chat_chips.continue_chips(result, req.question or "", req.history, current, today, _composer_voice(), _says_cannot, chat_chips.week_reader(req.session))
    return result, follow, current, older


def _composed_grounding_event(req: _StreamRequest, result: dict, asks: list[str] | tuple = ()) -> dict:
    return {
        "type": "grounding",
        "sentences": result["grounding"],
        #: What to ask next, built from what the answer found and did
        #: not say (INBOX 725): the chips under a composed answer,
        #: which asks no model for them.
        #: Four at most, the closing asks (the note's own) kept whole.
        "next": [*result["next"][: 4 - len(asks)], *asks],
        #: `by_model: False`: no model wrote a word of it, so a low count
        #: is the app's own joining words and picture readings, and the
        #: notice says that rather than "the model's own writing".
        "support": _composed_support(result),
        "exact": True,
        #: The engine's own answer through the same validators
        #: (decisions 52 to 54): empty when every maxim holds.
        "checks": validate.report(result, req.question)["findings"],
        #: The insight lines said, for their Confirm and Not right.
        "insights": result.get("insights", []),
        #: A digest (decision 70) cites one mark a line and is not
        #: followed by the sources again: the right column is them.
        "digest": bool(result.get("digest")),
        "offer": result.get("offer"),
    }


def _with_next_step(text: str, size: str, req: _StreamRequest, cited: list[str] | None = None, listed: bool = True) -> tuple[str, list[str]]:
    """The answer's next step: the screen-aware closing line when the screen
    is known, else the chips for the cited note (INBOX 1466: the prose offer
    "Next, I can open ..." is the follow-on strip's now, not both). Left off
    by Quick and by an answer that already ends in a question."""
    if size == "short" or text.rstrip().endswith("?"):
        return text, []
    recent, seed = _reply_seed(req)
    #: An answer scoped to the open note or category does not close on the
    #: notebook's newest note, which may be about something else entirely.
    #: Nor on a note the answer never used ("what caused ww1" ended with an
    #: offer to open the Biology note): a closer names a note the answer cited.
    named = [] if req.body.note_ids else (cited if cited is not None else _newest_titles(req.session, 1))[:1]
    #: An answer from the notes ends on the notes, never on a how-to for the
    #: app ("what have I written about uni" closed on "A good next question
    #: here: how do I ask about one note", INBOX 1420).
    aware = composer_aware.closing(_awareness(req), f"{seed}:{req.question}", recent, related=not cited, asked=req.question or "", cited=cited or ()) if req.body.screen else ""
    if aware:
        req.tip = aware
        req.tip_note = (req.body.open_note_id or 0) if composer_aware.resumes(_awareness(req), aware) else 0
        return text, []
    if not named:
        return text, []
    #: Its heading, not a whole first line ("Project Atlas budget: Sam says ..."): a chip is short.
    name = named[0] if len(named[0]) <= 40 else named[0].split(": ", 1)[0].strip()
    return text, [f"Open {realise.in_quotes(name)}", *([f"What is left in {realise.in_quotes(name)}?"] if listed else [])]


def _with_left_out(text: str, prepared: dict, missed: bool) -> str:
    """A scan that stopped at its cap says so, whatever the answer is (L-chat-1103)."""
    if prepared.get("scan_left_out") and not missed:
        return f"{text}\n\n{composer_money.left_out_line(str(prepared.get('search_mode')))}"
    return text


def _beside_the_point(req: _StreamRequest, result: dict, follow, missed: bool) -> list | None:  # noqa: ANN001
    """What a general question gets when the notes only share a word with it, with no model and no web to ask instead."""
    if follow or req.ollama.is_running() or _web_allowed(req) or _web_pref_on() or _leans_on_a_frame(req.question or "", req.history or []):
        return None
    return chat_service_any.beside_the_point(req, result, missed, user_now(deps.get_config()).date(), _reply_seed(req)[1])


def _instead_of_a_miss(req: _StreamRequest, prepared: dict, result: dict, follow, missed: bool) -> list | None:  # noqa: ANN001
    """The app's help for a question that reads as the app's, else the nearest note, else the reminder, contact or
    file of that name, when no note answers."""
    if missed and (helped := onebox.instead_of_a_miss(req)) is not None:
        return [*chat_web.nothing_found_meta(prepared), *helped]
    nearest = chat_nearest.instead_of_a_miss(req, result, follow, missed, composer._words)
    return nearest if nearest is not None or follow else chat_by_name.events(req, None if missed else result, composer._words, composer_unplaced.unplaced)


def _on_a_miss(req: _StreamRequest, missed: bool) -> list:
    return chat_general.offer(req) or _web_chip(req) if missed else []


def _with_nothing_found(prepared: dict, events: list) -> list:
    """A question back is no answer from the notes searched: no "Sources: 1 note" under it (lane DT)."""
    return events if events[0].get("type") == "meta" else [*chat_web.nothing_found_meta(prepared), *events]


def _composed_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list:
    """**A composed answer** (INBOX 688): the notes' own sentences, chosen
    by the question's shape and laid out as an answer, every clause a
    quote or a measured value (`ai/composer.py` says how). One piece,
    no stream to wait on; its grounding rows are exact, marked so, and
    the re-grounding leaves them alone.

    **And the Chat tab's answer whenever no model runs** (INBOX 725, the
    owner: "the composer response should also be able to be viewed in
    chat messages"). It replaced `extractive.answer` here, the forty-
    word passages under an apology: the composer quotes whole sentences
    under the same rule. A running model still answers every Chat turn."""
    result, follow, current, older = _composed_result(req, prepared)
    if (howto := _app_howto_events(req, result, follow)) is not None:
        return howto
    result = chat_nearest.off_subject(req, result, follow, composer._words)
    said_none, missed = _said_none_or_missed(result)
    if (instead := _instead_of_a_miss(req, prepared, result, follow, missed)) is not None:
        return instead
    if plain := _beside_the_point(req, result, follow, missed):
        return [*chat_web.nothing_found_meta(prepared), *plain]
    if missed:
        if (redirected := _missed_events(req, follow, ollama_running, result)) is not None:
            return _with_nothing_found(prepared, redirected)
    text, asks = _composed_text(req, prepared, result, follow, missed=missed, said_none=said_none)
    text = chat_nearest.with_verdict(req, text, result, follow, composer._words)
    text = _with_older(text, _older_dates(req, current, result, older), result)
    text = _changed_line(req, text, current, result)
    text = _with_words_only(text, prepared, result, req.session)
    text = _with_left_out(text, prepared, missed)
    text = chat_items.with_empty_boards(text, prepared["notes"], req.question)
    text = _with_lapsed(text, current, result, req)
    text = _in_persona(req, result, text, missed=missed)
    #: The app's own place the words name ("code editor"), linked after the notes' answer (the owner, 2026-12-13).
    text, link = feature_link.with_link(req.question, text, follow)
    chat_service_walk.with_pickup(req, result)
    events: list = [*_records_meta(req, prepared, result, missed), {"type": "answer", "delta": text}, *_on_a_miss(req, missed), *req.tip_events(), *_frame_events(result)]
    #: Every question the finished text suggests is a chip (INBOX 1497); one
    #: the grounding event already carries is not said twice.
    suggested = [q for q in ask_chips.lift(f"{text}\n{req.tip}") if q not in (result.get("next") or []) and q not in asks]
    suggested = [*chat_service_walk.offer_chips(req), *suggested]
    if result["grounding"]:
        _name_documents(req.session, result["grounding"])
        chat_items.sourced(result["grounding"], prepared["notes"])
        events.append(_composed_grounding_event(req, result, [*asks, *suggested]))
        #: The notes linked to the ones it cited: the related row (INBOX 1466).
        related = _linked_unless_walk(req, result, prepared["raw_results"])
        if related:
            events.append({"type": "related", "items": related})
    elif chips := _next_asks(req, result, missed, asks, suggested):
        events.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": chips}})
    return feature_link.offer_events(events, link)


def _next_asks(req: _StreamRequest, result: dict, missed: bool, asks: list, suggested: list) -> list:
    """The chips a composed answer ends with: its own, or after a miss the note that is not there yet, then the notebook's
    own subjects, never the generic trio (L-chat-951, L-chat-8503)."""
    if (said := [*asks, *suggested][:4]) or not missed:
        return said
    #: How the app works is no note that is missing ("undo"), nor is the rest of an answer that was whole ("tell me more").
    about = "" if result.get("shape") == "help" or composer_dialogue.asks_more(req.question or "") else _missing(req.question or "", result)
    return [*([f"Make a note about {about}"] if about else []), *chat_recent.own_asks(req.session)[:2]]


def _missing(question: str, result: dict) -> str:
    """What a miss was about, as the question said it: the words no note holds, or its subject; "" when it is no name."""
    named = [str(part[1]) for part in result.get("parts") or [] if part[0] == "asked"][:1] or [" ".join(composer.subject_terms(question))]
    found = re.search(rf"\b{re.escape(named[0])}\b", question, re.I) if named[0] else None
    return found.group() if found and len(found.group()) <= 40 else ""


def _cited_records(prepared: dict, result: dict) -> list[dict]:
    """Over the newest-notes fallback, Matching records lists what the answer cites, its notes
    and documents, and the items the question matched, not the newest notes it never used
    (L-chat-661, L-chat-663): a second meta with those rows. [] when the first meta stands."""
    rows = result.get("grounding") or []
    if not str(prepared.get("search_mode") or "").endswith("recent") or not rows:
        return []
    cited = {("note", row.get("note_id")) for row in rows if row.get("kind") in (None, "note")}

    def kept(row) -> bool:  # noqa: ANN001
        #: Only a note is there as one of the newest; any other row is there because its words matched (an empty map by its title).
        kind = getattr(row, "kind", None)
        return kind is not None or ("note", row.id) in cited

    rows_now = [row for row in prepared["raw_results"] if kept(row)]
    if len(rows_now) == len(prepared["raw_results"]):
        return []
    prepared.update(raw_results=rows_now, search_mode="named")
    return [meta_event(web=False, search_mode="named", composed=True, raw_results=[lean_row(r.model_dump(mode="json")) for r in rows_now])]


def _records_meta(req: _StreamRequest, prepared: dict, result: dict, missed: bool) -> list[dict]:
    """The meta event that settles Matching records for a composed answer, or none when the search's stands."""
    if missed:
        return chat_web.nothing_found_meta(prepared)
    return _cited_records(prepared, result) or _floored_records(req, prepared, result)


def _floored_records(req: _StreamRequest, prepared: dict, result: dict) -> list[dict]:
    """Matching records cut at the answer's own floor: a note found by meaning alone, that the answer
    neither cites nor holds a word of the subject in, is not listed beside it (L-chat-698). [] when nothing is cut."""
    rows = result.get("grounding") or []
    if not rows or prepared.get("search_mode") in ("recent", "none", "named", "dated", "window", "stats"):
        return []
    cited = {row.get("note_id") for row in rows}
    dumped = [r.model_dump(mode="json") for r in prepared["raw_results"]]
    from tessellate.ai import composer_extra  # its front door (tests/test_composer_boundary.py)

    out = composer_extra.composer_records_floor.below_floor(req.question, dumped, cited)
    if not out:
        return []
    kept = [r for r, d in zip(prepared["raw_results"], dumped, strict=True) if not (d.get("kind") in (None, "", "note") and d["id"] in out)]
    prepared.update(raw_results=kept)
    return [meta_event(web=False, search_mode=prepared["search_mode"], composed=True, match_info=prepared["match_info"],
                       connected_ids=sorted(prepared["connected_ids"]), raw_results=[lean_row(r.model_dump(mode="json")) for r in kept])]


def _said_none_or_missed(result: dict) -> tuple[bool, bool]:
    #: The open note said it holds none ("This note does not give a date"): a
    #: finished answer, not a miss to send to the web or to "general knowledge".
    said_none = str(result.get("shape") or "").startswith("open_")
    #: A note's own day is an answer with no quote to ground (`composer._written_when`).
    return said_none, not result["grounding"] and not said_none and not result.get("answered")


def _app_howto_events(req: _StreamRequest, result: dict, follow) -> list | None:  # noqa: ANN001
    """A request for one of the app's tools or processes ("run the skill", "walk me through
    backing up") is the Guide's steps and a button that opens or runs it, not the notes that
    share its words (`app_howto`, the owner 2026-12-07). A help answer is already the app's."""
    if result.get("shape") == "help":
        req.drew.add("app")
        return None
    follow = follow and not app_howto.standalone(req.question or "")
    howto = None if follow else app_howto.answer(req.question or "")
    #: A note that says every word asked answers it, not the Guide (L-chat-480).
    if howto is None or app_howto.notes_say(req.question or "", [*_cited_titles(req.session, result), *(str(r.get("sentence") or "") for r in result.get("grounding") or ())]):
        return None
    req.drew.add("app")
    #: Exact and empty: the Guide's words are the app's, never matched to a note after the fact.
    cites = {"type": "grounding", "sentences": [], "next": [], "support": grounding.composed_support(None, []), "exact": True}
    return [{"type": "answer", "delta": howto["text"]}, cites, *([{"type": "offer", "offer": howto["offer"]}] if howto["offer"] else [])]


def said_events(req: _StreamRequest, events):  # noqa: ANN001, ANN201
    """The composer's words as said: bare when the brevity words cut them
    (`req.bare`, L-chat-420), never varied then; otherwise `varied_events`."""
    return events if req.bare else varied_events(req, events)


def varied_events(req: _StreamRequest, events):  # noqa: ANN001, ANN201
    """A no-model turn's events with the composer's own lead said another way
    each chat (`persona_vary`, L-chat-393): the found, nothing-found, count and
    list leads, the Confirm line and the follow-on chips, in the persona's voice
    when one is on. The first answer of a new chat keeps its words; a request
    for the bare answer ("just the count", "one line") is cut to it instead."""
    plain, history = persona_vary.plain_asked(req.question), req.history or []
    it = iter(events)
    for event in it:
        if (not plain and not history) or not isinstance(event, dict) or event.get("type") != "answer":
            yield event
            continue
        rest = [event, *it]
        text = "".join(str(e.get("delta") or "") for e in rest if isinstance(e, dict) and e.get("type") == "answer")
        others = [e for e in rest if not (isinstance(e, dict) and e.get("type") == "answer")]
        if plain:
            text = persona_vary.terse(text, plain)
        else:
            text, others = _varied(req, text, others, len(history))
        yield {**event, "delta": text}
        yield from others
        return


def _varied(req: _StreamRequest, text: str, others: list, turn: int) -> tuple[str, list]:
    """(the answer's own lead reworded, the events with the chips reworded): chosen by the chat's seed
    and the persona, a step per turn past what recent answers said, the facts kept word for word."""
    recent, seed = _reply_seed(req)
    voice = _persona_voice(req)
    plain_voice = tuple(voice.names) == ("atlas",)
    key, parts = persona_vary.for_voice(seed, voice)
    found = next((e for e in others if isinstance(e, dict) and e.get("type") == "grounding"), None)
    #: A digest row's sentence is the composer's own line ("The first item is Milk (not done)."), its source the
    #: note's words: only those make an answer "what you wrote" (L-329).
    quotes = [str(r.get(k) or "") for r in (found or {}).get("sentences") or [] for k in (("source",) if r.get("digest") else ("sentence", "original"))]
    text, _shape = persona_vary.reword(text, key=key, turn=turn, recent=recent, quotes=quotes, voice=parts, dressed=bool(found) and not plain_voice)
    if found and found.get("next"):
        others = [{**e, "next": persona_vary.offers(list(e["next"]), key=key, turn=turn)} if e is found else e for e in others]
    return text, others


def _in_persona(req: _StreamRequest, result: dict, text: str, *, missed: bool) -> str:
    """A grounded answer in the chat's persona, no model (`persona_answer`, the
    owner 2026-12-07): its opening and closing lines, read from the persona's
    prompt and name as the greeting is (`routes_insights`). A miss keeps its own
    words; a digest's count or who card keeps its lead paragraph first."""
    #: "Just the count", "one line", "no chatter": the bare answer, never dressed (L-chat-393).
    if missed or not result["grounding"] or req.bare or persona_vary.plain_asked(req.question):
        return text
    voice = _persona_voice(req)
    lead = not (result.get("digest") and (result.get("support") or {}).get("shape") in ("count", "who"))
    #: One order of the voice's lines per chat (its first question), one step
    #: per turn and per Ask again, past what recent answers said: no repeats.
    history = req.history or []
    chat = str((history[0].get("question") if history else None) or req.question)
    recent, _seed = _reply_seed(req)
    turn = len(history) + int(req.body.attempt or 0)
    now = user_now(deps.get_config())
    out = persona_answer.dressed(text, voice, chat, lead=lead, turn=turn, said=recent, hour=now.hour)
    #: Coach's one next step and Analyst's list of figures (L-chat-952), under the notes' own answer.
    extra = None
    if "coach" in voice.names:
        extra = persona_jobs.next_step(req.session, text, _cited_titles(req.session, result), now)
    elif "analyst" in voice.names and not persona_answer.is_structured(text):
        extra = persona_jobs.figures(text)
    return f"{out}\n\n{extra}" if extra else out


def _about_the_world(question: str) -> bool:
    """A question for the web, never one that names a day still to come: that is the person's calendar (audit 1222 c1)."""
    return (personal.general(question) or composer_general.asked(question) or guide_outside.world_how_to(question)) and not composer_extra.composer_plan.on_a_day_ahead(question, user_now(deps.get_config()).date())


def _world_reply(req: _StreamRequest, result: dict, *, missed: bool, follow) -> str:  # noqa: ANN001
    """"what's the capital of France" found nothing: the world, said so, not "nothing about capital". "What is this" is the open note (audit 1031 C11); a help answer is the app's own (L-chat-182)."""
    question = req.question or ""
    if not missed or follow or result.get("shape") == "help" or _leans_on_a_frame(question, req.history or []) or composer_digest_sentences.about_this(question):
        return ""
    if _about_the_world(question) or personal.the_thing(question):
        return _of_the_world(req)
    return "" if req.ollama.is_running() else _near_card(req)


def _leans_on_a_frame(question: str, history: list) -> bool:
    """"which came first" under three words after a framed answer leans on it, never the world (L-chat-479)."""
    return len(question.split()) < 4 and any(isinstance((t or {}).get("frame"), dict) for t in history[-2:])


def _near_card(req: _StreamRequest) -> str:
    """The app's own card nearest a question that no note answers, before "nothing in your notes"; "" when it has none."""
    near = composer_general.answer(req.question or "", user_now(deps.get_config()).date(), _reply_seed(req)[1])
    return near.text if near is not None and near.kind == "near" else ""


def _of_the_world(req: _StreamRequest) -> str:
    """What the notes lack, when the thing asked of is one's own ("when is the dentist"); else that it is general knowledge."""
    allowed, pref, question = _web_allowed(req), _web_pref_on(), req.question or ""
    if (own := personal.unsaid_reply(question, allowed, web_pref=pref)) or allowed or pref or req.ollama.is_running():
        return own or personal.general_reply(allowed, web_pref=pref, by_choice=req.body.answer_from == "notes" and req.ollama.is_running())
    if composer_general.one_of_theirs(question):  # "what day does the bin lorry come", "where is my umbrella"
        return "None of your notes has that yet. Keep it in one and I can tell you whenever you ask."
    if (who := composer_general.somebody(question)) and chat_pool_repo.containing_text(req.session, who, 1):  # "does Maya like surprises"
        return f"Your notes mention {who}, but none says that."
    meant = composer_general.meant(question, user_now(deps.get_config()).date(), _reply_seed(req)[1])
    return meant.text if meant else _near_card(req) or composer_general.not_held(composer_general.read(question, _reply_seed(req)[1]))


def _once_per_chat(footer: str, history: list | None) -> str:
    """`footer` unless an earlier answer of this conversation already carried it."""
    said = footer.strip()
    return "" if said and any(said in str(row.get("answer") or "") for row in history or []) else footer


def _composed_text(req: _StreamRequest, prepared: dict, result: dict, follow, *, missed: bool, said_none: bool) -> tuple[str, list[str]]:  # noqa: ANN001
    """The composed text and the asks that close it (`_with_next_step`)."""
    text = result["text"]
    asks: list[str] = []
    #: A note attached is what is asked about, so a miss is never "general knowledge".
    world = "" if req.body.note_ids else _world_reply(req, result, missed=missed and not result.get("held"), follow=follow)
    text = world or chat_nearest.names_what_is_missing(req.session, text, composer_general.note_words)
    if world and world.endswith(composer_general.NEAREST_BELOW):
        asks = composer_general.near_asks(req.question or "")
    #: Said once per conversation, and never under a question about the world (L-chat-488).
    if missed and not world:
        text += _once_per_chat(_search_footer(prepared, result), req.history)
    size = composer_tone.length(_resolve_mode(req.body.mode))
    if not follow and ((result["grounding"] and not said_none) or (said_none and req.body.screen)):
        text, asks = _with_next_step(composer_tone.fit(text, size, composer_tone.supporting(text, _cited_bodies(req.session, result)) if size == "long" else ()), size, req, _cited_titles(req.session, result), _first_cited_has_list(req.session, result))
    return text, asks


def _missed_events(req: _StreamRequest, follow, ollama_running: bool, result: dict) -> list | None:  # noqa: ANN001
    """The composer found nothing: ask what was meant (an unknown action, or a
    message nothing placed), or turn to the web when it is on and was asked
    for or the question is about the world; None leaves the composer's own words."""
    if not follow and not ollama_running and not req.images_raw:
        asked = _to_do_events(req) or _asked_back_events(req, result)
        if asked is not None:
            return asked
    if ollama_running or not _web_allowed(req):
        return None
    return _web_events_or_down(req, follow.question if follow else req.question) if follow or composer_unplaced.worthy(req.question or "") else None


def _to_do_events(req: _StreamRequest) -> list | None:
    """"I need to call the plumber tomorrow": how to be reminded; the page draws its chip in Chat only."""
    return said_where.to_do(req.question or "", user_now(deps.get_config()), not req.body.notes_only)


def _asked_back_events(req: _StreamRequest, result: dict) -> list | None:
    """What an instruction nothing understood asks back (`composer_suggest`),
    or the question for banter and bare words (`_unplaced_events`)."""
    unknown = composer_suggest.unknown_action(
        req.question or "", _newest_titles(req.session), embed=_composer_embed(), seed=_reply_seed(req)[1])
    if unknown is not None:
        return _suggest_events(unknown)
    #: A feature word the composer answered ("timer": one of the app's own tools)
    #: is its answer, not a message nothing placed.
    placed = result.get("shape") == "help"
    return _unplaced_events(req) if not placed and composer_unplaced.unplaced(req.question or "") else None


def _web_events_or_down(req: _StreamRequest, question: str) -> list | None:
    """The web's answer to `question`, or the buttons that fix a search that
    could not run; None when it ran and found nothing."""
    web = _web_answer(req, question)
    if web:
        return [chat_web.NOT_NOTES, *_web_events(*web)]
    if req.web_down:
        return [chat_web.NOT_NOTES, *_offer_events(composer_web.search_down(req.web_down, *_search_service(), can_start=_can_start_searxng()))]
    return None
