"""Split out of `chat_service.py` so that file stays under its size line: the retrieval stage of a turn: planning the question, searching and ranking notes, dating and context notes.

Moved whole, behaviour unchanged. Names tests patch on `chat_service` are
read back through `_cs()` at call time so the patch still takes effect.
"""
from __future__ import annotations

import sys
from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.ai import attached_ask, composer, composer_ask, composer_digest_sentences, glossary, list_pool, note_rank, note_recency
from tessellate.ai import composer_intent, composer_links, done_jobs
from tessellate.ai import (
    intent,
    notebook_stats,
    skills,
    tools,
)
from tessellate.core import clock, deps
from tessellate.core.config import user_now, week_first_day
from tessellate.entry import manager, private_space
from tessellate.search import search_manager
from tessellate.repo import memberships
from tessellate.api.chat_attach import _MEDIA_REF, _files_on, _note_dates, _time_words
from tessellate.api.chat_request import ChatRequest
from tessellate.api.chat_pool import (
    _as_unit,
    _Found,
    _NoteCtx,
    _composer_reads,
    _document_row,
    _glossary,
    _units,
    _holds_read_text,
    _in_window,
    _keep_window,
    _note_content,
    _records_beside,
    _slips_put_right,
    _whole_pool,
    _widened,
    _with_each_side,
    _with_holders,
    _with_neighbours,
    _with_records,
)
from tessellate.api import chat_general, chat_pinned, chat_table_gate, chat_turn
from tessellate.api.chat_turn import _meaning_loading, _social_line




def _cs():  # noqa: ANN202
    """`chat_service` read at call time, from `sys.modules` (it imports this module, so no import statement points back)."""
    return sys.modules["tessellate.api.chat_service"]



def _resolve_plan(body: ChatRequest) -> dict | None:
    """Turn "work through this plan" into a run, in the same shape as a skill.

    Re-validated through `tools.validate_make_plan` rather than trusted, so a
    plan that arrives with one step, twenty steps or its own numbering is
    refused (or tidied) by the same rules that produced it. 422 rather than a
    silent trim: a plan that quietly loses its last two steps is exactly the
    "did the first part and stopped" failure this whole mechanism exists to
    prevent, arriving from the other end.
    """
    if body.plan is None:
        return None
    try:
        checked = tools.validate_make_plan(
            {"goal": body.plan.goal, "steps": body.plan.steps}
        )
    except tools.ToolError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    plan = skills.ad_hoc_plan(checked["goal"], checked["steps"])
    return {
        "skill": plan,
        "question": skills.run_instruction(plan, {}),
        # No allowlist: see `skills.ad_hoc_plan`. Each step is focused on its
        # own text instead of on a guess made from one sentence.
        "tools": None,
        "acts": True,
    }


def _worked_out(question: str):
    """**Worked out, like a count** (CHAT_PLAN decision 41): a sum, a
    conversion, the time. Its sentence is exact and needs no model, so it
    travels the counted answer's road: no retrieval, said as it is.
    Translating and writing (`utilities.GENERATIVE_VERBS`) are a model's job
    when one runs: those are chat."""
    from tessellate.ai import utilities

    kind = utilities.kind_of(question)
    if kind == "weather" and (chat_turn.model_may_run() or utilities.web_on()):
        #: "The weather is not something this app knows" is the answer only with
        #: no model and no web; with either, the turn is a general question and
        #: goes to them (the owner, 2026-10-27: a weather follow-on came back
        #: from the composer with a model up and Web on).
        return intent.NOTES, None
    worked = None
    if kind not in ("translate", "generate") or not chat_turn.model_may_run():
        now = user_now(deps.get_config())
        worked = composer.compose(question, [], today=now.date(), now=now.replace(tzinfo=None))
    if worked and worked["shape"] == "utility":
        return intent.UTILITY, notebook_stats.StatAnswer(kind="utility", text=worked["text"], facts=[])
    return intent.SMALLTALK, None


def _from_records(question: str, session: Session):
    """**The app's own records** (CHAT_PLAN A3): "what did I search yesterday",
    "what ran overnight", "when did I last back up" are read from History, the
    job records and the backup folder, with times, and never searched for in
    the notes."""
    from tessellate.ai import records

    if not records.asks(question):
        return None
    config = deps.get_config()
    return records.answer(question, session, now=user_now(config), data_dir=config.data_dir)


def _runs(session: Session, question: str):
    """**The runs in the notes as rows of a table** (L-chat-629, `ai/run_query`):
    a list, a table, a count, the fastest, a total, read the same with a model
    up (it is handed the rows as facts) or down."""
    from tessellate.ai import run_query
    from tessellate.ai.stat_answer import StatAnswer
    from tessellate.repo import visible_notes

    from tessellate.ai import composer_extra

    if not run_query.asks_runs(question) or composer_extra.more_asks(question):
        return None  # "chart my runs by week" is drawn (L-chat-414), not said as rows
    notes = visible_notes.all_rows(session)
    said = run_query.answer(notes, question, user_now(deps.get_config()))
    return StatAnswer("runs", said) if said else None


def _counted(session: Session, question: str):
    """**A count, read as the Statistics page's ask box reads it** (`ai/stats_say.reply`), so the two give one number
    (owner, 2026-12-22). Only where the question asks for a number: one that asks to see things is still answered
    with the things."""
    from dataclasses import replace

    from tessellate.ai import composer_lists, query_answer, stats_say

    config = deps.get_config()
    said = stats_say.for_chat(question, session, user_now(config), week_first_day(config), by_name=bool(composer_lists.counted_things(question)))
    #: The ask box says a figure from the notebook's tables where it can, so the model is handed that sentence too.
    tabled = query_answer.answer(question, session, user_now(config).replace(tzinfo=None)) if said else None
    if not isinstance(tabled, query_answer.Said) or tabled.plan.agg not in query_answer.FIGURES or not tabled.value:
        return said
    #: A count its own reader says better ("2 boards and 1 mind map") is that reader's here as well.
    return said if chat_table_gate.left_to_the_composer(tabled, question) else replace(said, text=tabled.plain)


def _activity(session: Session, question: str):
    """**What the person did in a window, every kind** (owner-1026b K20):
    notes, documents, boards, maps and reminders made, edited, binned or
    ticked off, read from the rows (`ai/activity.py`); None when the
    question is not an own-activity question with a window."""
    from tessellate.ai import activity_ask

    return activity_ask.answer(question, session, user_now(deps.get_config()))


def _computed_answer(session: Session, question: str, detected: str, as_of, attached: list) -> tuple[str, object]:  # noqa: ANN001
    #: **A question about the notebook's shape is answered by counting it**
    #: ("what are my most common tags", "categories with the most notes").
    #: Retrieval cannot answer those, and no tuning would: semantic search finds
    #: the notes most *like* a question, and that is not like any note. It used
    #: to retrieve five arbitrary notes and have the model decline or invent a
    #: ranking from a five-note sample. The facts are computed exactly, from
    #: rows; the model still writes the sentence when it runs (the answer is
    #: handed to it as ground truth), and with the model stopped the computed
    #: sentence is a complete answer on its own.
    #: "is this working" listed the week's notes (INBOX 1485): a social turn
    #: is never read as a question about what was done.
    if detected == intent.SMALLTALK and _social_line(question):
        return detected, None
    #: Counted by the notes' unit code where only that is written (L-chat-3670); the question itself is unchanged.
    question = _as_unit(session, question)
    stats = (_runs(session, question) or _counted(session, question) or _activity(session, question)) if as_of is None and not attached else None
    if stats is not None:
        return intent.NOTES, stats
    stats = notebook_stats.answer_chat(question, session, as_of, user_now(deps.get_config())) if detected == intent.NOTES else None
    if detected == intent.UTILITY:
        detected, stats = chat_general.made_by_model(question, chat_turn.model_may_run(), *_cs()._worked_out(question))
    if stats is None and as_of is None and not attached:
        stats = _from_records(question, session)
    return detected, stats


def _recall_window(session: Session, question: str, found: _Found) -> None:
    #: **A recall by time reads the window, not a ranking** (CHAT_PLAN decision
    #: 31): "what did I do last week" is every note of that week, newest first,
    #: which five notes ranked by likeness never were.
    asked = composer.plan(question, user_now(deps.get_config()).date())
    if not asked.window:
        return
    if asked.kind == "recall" or (not found.entries and not asked.terms and asked.window_phrase):
        _in_window(found, session, asked, question)
    elif found.entries:
        _keep_window(found, asked)


def _search_notes(session: Session, question: str, found: _Found, attached: list, as_of, locale: str | None, composed: bool = False, widen: int = 0) -> None:  # noqa: ANN001
    #: Searched with the person's own abbreviations spelt out ("what's due in
    #: CC" also finds the notes that say Cloud Computing, B7).
    found.meaning_loading, found.meaning_off = _meaning_loading(), _cs()._meaning_off()
    #: A long message is searched for on its asking sentences, as the composer reads it (decision 75).
    question = composer_intent.without_event_window(_slips_put_right(composer.focus(question)))
    hit = search_manager.retrieve_detailed(
        #: A subject word reaches the notes that name it by unit code only ("accounting", ACC2100; L-chat-741).
        session, glossary.expand_units(glossary.expand(question, _glossary(session)), _units()),
        deps.get_embeddings(), limit=search_manager.widened_limit(widen),
        locale=locale, unscoped=widen > 0,
    )
    #: "The latest notes about running", "my last 2 notes": the notes the
    #: request counted, not those widened by what the subject sounds like.
    counted = note_recency.recency(question, bare=len(question.split()) <= 3)
    #: The composer's own pool only where the composer answers (decision 75): a model reads the search's.
    if counted is not None and not (composed and _composer_reads(question)) and (counted.subject or counted.said_count or hit.mode == "recent"):
        found.entries = list(hit.entries)
    else:
        entries = _with_neighbours(session, question, _widened(session, question, hit.entries, scope=hit.category), scope=hit.category)
        entries = _with_holders(session, question, _with_records(session, question, _with_each_side(session, question, entries, locale), locale), locale)
        found.entries = list_pool.pool(session, question, entries)
    found.mode = hit.mode
    found.connected_ids = hit.connected_ids
    found.match_info = hit.match_info
    found.when_phrase = hit.when_phrase
    found.mentioned = set(hit.mentioned)
    if not attached and as_of is None:
        _recall_window(session, question, found)
    if not attached:
        _whole_pool(session, question, found)


def _retrieve_for(session: Session, question: str, found: _Found, attached: list, attached_notes_only: bool, as_of, locale: str | None, composed: bool = False, held: bool = False, widen: int = 0) -> None:  # noqa: ANN001
    # `attached_notes_only`: the caller has already chosen the exact, closed set
    # of notes this turn should see; retrieval on top would only add notes
    # nobody asked for, matched against whatever the turn's own instruction
    # text happens to contain. Only when there is something attached to fall
    # back to, or an empty list would search nothing and answer from silence.
    if found.stats is not None:
        # Nothing to retrieve: the answer is a count, and five notes about
        # whatever the question sounded like would only be noise beside it.
        found.mode = "stats"
    elif intent.needs_retrieval(found.detected) and not (attached_notes_only and (attached or held)):
        _cs()._search_notes(session, question, found, attached, as_of, locale, composed, widen)
    elif attached_notes_only and attached and as_of is None and not composer_digest_sentences.about_this(question):
        found.entries = _records_beside(session, question, attached, locale)


def _rewind_as_of(session: Session, question: str, found: _Found, as_of, locale: str | None) -> None:  # noqa: ANN001
    #: **As of a date** (WORLD_CLASS_PLAN I5, row 23; `ai/timetravel.py`): the
    #: candidates are today's matches and every note whose past text matches,
    #: each read as it stood at the end of that day, those that did not exist
    #: then dropped. With none left the answer is the honest empty one, said
    #: without a model, never today's notebook.
    if as_of is None or not intent.needs_retrieval(found.detected):
        return
    from tessellate.ai import timetravel

    when = timetravel.end_of_day(as_of, user_now(deps.get_config()).tzinfo)
    rewound = timetravel.rewind_question(session, question, when, locale, deps.get_embeddings())
    found.entries, found.mode = [then.entry for then in rewound], "as of"
    found.connected_ids, found.match_info = set(), {}
    found.as_of_then = {then.entry.id: then for then in rewound}
    if not rewound:
        found.stats = notebook_stats.StatAnswer(
            kind="as_of_empty",
            text=(
                f"There are no notes from on or before {timetravel.day_words(as_of)} to answer "
                "from, so there is nothing to say about how things stood then."
            ),
            facts=[],
        )


def _placed(dates) -> dict | None:  # noqa: ANN001
    """The first date a note's text names, as the timeline's feed places the note
    (`routes_timeline._place_notes`: the lowest-id mention), or None."""
    first = next(iter(dates), None)
    if first is None:
        return None
    return {"on": first.at.date().isoformat(), "phrase": first.phrase, "precision": first.precision}


def _local_day(when, zone) -> str:  # noqa: ANN001
    """The person's day of a stored UTC instant, as an ISO date ("" for none)."""
    if when is None:
        return ""
    return clock.aware_utc(when).astimezone(zone).date().isoformat()


def _context_note(ctx: _NoteCtx, entry) -> dict:  # noqa: ANN001
    found, as_of = ctx.found, ctx.as_of
    #: A job in it that is done says so, to the composer and the model alike (L-general-8403).
    finished = ctx.marked.quotes(entry.id, entry.content or "") if ctx.marked and as_of is None else []
    content = done_jobs.said(_note_content(ctx, entry), finished)
    return {
        # id lets agent-mode tool calls target these notes; the plain librarian
        # prompt simply ignores it.
        "id": entry.id,
        "content": content,
        "draft": bool(entry.is_draft),
        "finished": finished,
        #: How many pictures the note holds: the prompt says so, because the
        #: answer shows them beside this note's citation (INBOX 502).
        "pictures": len(set(_MEDIA_REF.findall(entry.content or ""))),
        "category": ctx.category_names.get(entry.category_id, manager.UNCATEGORISED),
        "also_in": ctx.also_in.get(entry.id, []),
        # Marked so the prompt can say which notes the user chose.
        "attached": entry.id in ctx.attached_ids,
        "pinned": entry.id in ctx.pinned_ids,
        # Clipped from the web or imported (SEC-02): the agent starts the turn
        # tainted, so writes and reaching out ask first.
        "from_outside": manager.came_from_outside(entry) or _holds_read_text(content),
        # ...and which arrived by the graph rather than by the search. The
        # prompt renders this as a caveat, so an answer can say "you linked this
        # to the note about X" instead of implying it was a hit.
        "connected": entry.id in found.connected_ids,
        "dated_in_window": entry.id in found.mentioned,
        #: Written before the window a recall asked about and edited in it: the day it changed (L-chat-310).
        "changed_in_window": _local_day(entry.edited_at, ctx.zone) if entry.id in found.changed else "",
        # Already computed (match_info feeds the frontend's similarity/hops
        # badges) and shown to the user, just never reached the model itself.
        # Asked for directly: "can the ai see the link reasons and similarity
        # scores in the searches?"
        "match_info": found.match_info.get(entry.id),
        #: The day it was written, and edited if since (wrapup-0927 10 n): with
        #: no dates a model guessed "your last entry" from the listing order.
        "written": _note_dates(entry, ctx.zone)
        + (f", as it read on {as_of.day} {as_of:%B %Y}" if entry.id in found.as_of_then else ""),
        "dates": _time_words(ctx.time_words.get(entry.id, []), ctx.today, ctx.found.asked),
        #: The day the timeline files it under when that is not the day it was written
        #: (the first date its text names; INBOX 1739), so an answer says both days.
        "placed": _placed(ctx.time_words.get(entry.id, [])),
        #: Its tags and the files on it, which the model never saw (INBOX 594,
        #: the owner: "it only mentions one of the sketches not all the
        #: sketches").
        "tags": manager.entry_tags(entry),
        "files": ctx.files_on.get(entry.id, []),
    }


def _attached_then(session: Session, attached: list, as_of, found: _Found) -> list:  # noqa: ANN001
    """An attached note is read as of the day too, and one written after it is
    dropped: a 2020 answer listed today's note as "You attached it" (deep audit
    1212 ai row 2)."""
    from tessellate.ai import timetravel

    when = timetravel.end_of_day(as_of, user_now(deps.get_config()).tzinfo)
    kept = []
    for entry in attached:
        then = timetravel.text_as_of(session, entry, when)
        if then is not None:
            found.as_of_then.setdefault(entry.id, then)
            kept.append(entry)
    return kept


def _context_notes(session: Session, found: _Found, attached: list, attached_docs: list, attached_files: list, attached_boards: list, as_of) -> list[dict]:  # noqa: ANN001
    # Attached notes come first and are never dropped by the retrieval limit.
    # Anything retrieval also found is de-duplicated against them.
    if as_of is not None and attached:
        attached = _attached_then(session, attached, as_of, found)
    attached_ids = {entry.id for entry in attached}
    found.entries = attached + [e for e in found.entries if e.id not in attached_ids]
    pinned_ids = chat_pinned.lead(session, found, attached, as_of)
    if [*attached, *attached_docs, *attached_files, *attached_boards]:
        found.mode = "attached" if found.mode == "none" else f"attached + {found.mode}"
    now = user_now(deps.get_config())
    ids = [entry.id for entry in found.entries]
    ctx = _NoteCtx(
        session, found, attached_ids, now.tzinfo, now.date(),
        manager.entry_dates_bulk(session, ids), _files_on(session, ids), as_of,
        manager.bulk_category_names(session, found.entries),
        memberships.also_in_bulk(session, found.entries),
        pinned_ids=pinned_ids,
        marked=done_jobs.Marked(session),
    )
    notes = [_context_note(ctx, entry) for entry in found.entries]
    #: Listed newest first for "my last note": said on the first, which a small
    #: model otherwise ignores the order of (measured on a 1.5B model).
    if found.mode == "recent" and notes:
        next((n for n in notes if not n["pinned"]), notes[0])["newest"] = True
    notes.extend(_document_row(document, session) for document in attached_docs)
    # Library files, already shaped as context rows by `_attached_files`; mind
    # maps likewise (`_attached_boards` builds the outline).
    notes.extend(attached_files)
    notes.extend(attached_boards)
    return notes


def _texts(rows: list) -> list[str]:
    """The words of what is attached: a note, a document, or a file's or a map's row."""
    return [row["content"] if isinstance(row, dict) else manager.readable_content(row) if hasattr(row, "is_board") else f"{row.title} {row.content}" for row in rows]


def _retrieve_ranked(session: Session, question: str, found: "_Found", attached: list, attached_notes_only: bool, as_of: "date | None", locale: str | None, composed: bool = False, held: list | None = None, widen: int = 0) -> None:
    #: What is attached by hand (`held`: a document, a file or a map) is read first, and alone where it is what the question is about (audit 1222 A1).
    alone = attached_notes_only or bool(attached or held) and attached_ask.only(question, composer_ask.subject_terms(question), _texts([*attached, *(held or [])]))
    _cs()._retrieve_for(session, question, found, attached, alone, as_of, locale, composed, bool(held), widen)
    _rewind_as_of(session, question, found, as_of, locale)
    #: One ranker for every shape (audit 1029 C19): the note the subject
    #: names, then the one that defines it, then the rest as retrieved.
    if as_of is None and found.mode != "recent":
        found.entries = note_rank.lead(found.entries, question)
    stray = composed and composer_links.strays(question, found.entries, found.connected_ids, lambda e: manager.category_name_for(session, e))
    found.entries = [e for e in found.entries if e.id not in stray] if stray else found.entries
    #: A chat opened inside an open private space reads its sealed notes too (INBOX 1727).
    if intent.needs_retrieval(found.detected) and found.stats is None:
        found.entries += private_space.chat_notes(session, question, have={e.id for e in found.entries})
