"""The chat turn: the blocking flow behind `POST /chat` and the streamed flow
behind `POST /chat/stream`, moved whole out of `routes_chat.py`
(L-world-class-634, the routes there are now thin handlers).

Plain `def` so the blocking LLM call runs in FastAPI's threadpool. Imports the
`chat_*` helper layers (`chat_attach` ... `chat_turn`, see `routes_chat.py`'s
docstring) and never `routes_chat`. Tests patch names here, e.g.
`chat_service._prepare`, `chat_service._stream_lines`.
"""

from __future__ import annotations

import json
import time
from types import SimpleNamespace
from collections.abc import Iterator
from dataclasses import replace as with_changes
from datetime import date
from itertools import chain

from sqlalchemy.orm import Session

from tessellate.ai import agent_policy, verdicts, vocative, composer_ack, composer_ask, composer_dialogue, composer_general, composer_intent
from tessellate.ai import composer_digest  # noqa: F401  (tests patch composer_digest through this module)
from tessellate.ai import card_amend, cite_marks, answer_brevity, composer_story, consent, memory, own_facts, recognise, timetravel, why
from tessellate.ai import (
    acts,
    intent,
    librarian,
    question_noise,
    question_uncategorised,
    starter_acts,
)
from tessellate.ai.grounding import ground_answer_sentences, support as grounding_support
from tessellate.api import chat_people, chat_attach, chat_degrade, chat_items, chat_extra, chat_general, chat_held, chat_layout, chat_pool, chat_service_parts, chat_turn_kind
from tessellate.ai import chat_directives, writing_guides
from tessellate.core import activity, concurrency, deps, model_gate, private_turn, question_seal
from tessellate.core.config import user_now
from tessellate.search import chunks as search_chunks
from tessellate.api.chat_attach import _attached_boards, _attached_documents, _attached_files, _attached_media_files, _attached_notes, _grounding_candidates
from tessellate.api.chat_meta import check_meta
from tessellate.api.chat_request import ChatRequest, ChatResponse, _StreamRequest, _Turn, _apply_open, _chat_model_sees_images, _check_refs, _composed, _event, _image_caption_context, _in_full, _meta_event, _resolve_chat_images, _resolve_mode, _resolve_persona, _resolve_skill
from tessellate.api.chat_pool import _Found, _chat_payload, _frame_matches, _window_documents, _with_sources, mark_open_category
from tessellate.api.chat_recent import AGENT_SURFACE, ASK_SURFACE, _feature_for
from tessellate.api.chat_agent import HEARTBEAT_SECONDS, with_dry_run, stop_when_gone, _agent_events, consent_events, _first_agent_event
from tessellate.api.chat_said import MODEL_STOPPED_NOTE, MODEL_UNBACKED_NOTE, _app_answers, _asks_capability, _composed_lines, _in_notes, _late_panel, _newest_titles, _run_title, _save_ask_turn
from tessellate.api import chat_service_any, chat_service_scope, chat_service_composed, chat_turn, composer_choice, onebox, typed_line
from tessellate.api.chat_turn import _chat_reply, _checks_grounding, _composes_offline, one_turn_models, one_turn_provider, _detect_intent, _facts_turn, _is_composing, _log_question, model_chips, unbacked, _notes_first, _relay_events, _trim_answer, _uncut, _verdicts, _why, _will_answer
from collections.abc import AsyncIterator
from tessellate.api.chat_service_retrieve import _resolve_plan, _worked_out, _from_records, _activity, _computed_answer, _recall_window, _search_notes, _retrieve_for, _rewind_as_of, _placed, _context_note, _context_notes, _retrieve_ranked  # noqa: F401
from tessellate.api.chat_service_assist import _answer_voice, _chat_voice, _composer_voice, _meaning_off, _composer_embed, _assist, WEB_PAGES_DEADLINE, _web_pages, _web_answer, _web_events, _notes_answer_due, _reminder_window_args, _tool_read_events  # noqa: F401
from tessellate.api.chat_service_offline import _capability_response, _welcome, _hello_reply, _social_reply, _repair_reply, _call_events, _app_said, _stats_events, _exact_events, _fact_events, _no_notes_line, _with_older, _changed_line, _with_lapsed, _small_talk_events, _early_small_events, _conversational_messages, _personal_unsearched, _unplaced_events, _no_notes_events, _no_notes_answer  # noqa: F401
from tessellate.api.chat_service_composed import _digest_for, _told_sources, _earlier_rows, _compose_for, _compose_over, _composed_result, _composed_grounding_event, _with_next_step, _composed_events, _world_reply, _composed_text, _missed_events, _asked_back_events, _web_events_or_down  # noqa: F401
from tessellate.api.chat_service_slash import _guarded_slash_lines
from tessellate.api.chat_service_first import _early_events, _no_model_events, _plain_events, _pre_answer_events, _act_events, _act_planned_events, _forced_notes, _BULK_DELETE, _this_note_said, _extra_events, miscounts, _own_window, _charted, _this_note_events, _app_first_events, _quiz_turn, _first_events, _starter_events, _spoken_act, _exact_note_events, _note_tool_read, _follow_up, _tools_provider  # noqa: F401


@concurrency.prepping
def _prepare(
    session: Session,
    question: str,
    note_ids: list[int] | None = None,
    force_notes_intent: bool = False,
    attached_notes_only: bool = False,
    document_ids: list[int] | None = None,
    file_ids: list[int] | None = None, media_file_ids: list[int] | None = None,
    board_ids: list[int] | None = None, thing_refs: list[str] | None = None,
    surface: str = ASK_SURFACE,
    as_of: "date | None" = None,
    locale: str | None = None,
    skip_search: bool = False,
    composed: bool = False, widen: int = 0,  # widen: Ask again reads more notes (E62, decision 75)
    said: tuple[str, ...] = (),  # this chat's earlier questions: its own saved chat is no match (L-chat-664)
    for_model: bool = False, may_teach: str = "", more: bool = False, theirs: bool = False,  # a model writes the answer; it may be general knowledge (`chat_general`)
) -> dict:
    """The shared first half of both chat endpoints: retrieve entries,
    bump their usage counters, log the question, gather AI settings.

    A message that isn't about the notebook skips retrieval entirely, there's
    nothing to search for, and searching anyway is what made "hey" come back
    with a list of notes.
    """
    recognise.note_locale(locale)  # the browser's own language and region: which half of the year "summer" is
    attached = _attached_notes(session, note_ids or [])
    attached_docs = _attached_documents(session, document_ids or [])
    attached_files = _attached_files(session, file_ids or []) + _attached_media_files(session, media_file_ids or [])
    attached_files += chat_items.attached(session, thing_refs or [])
    attached_boards = _attached_boards(session, board_ids or [])
    detected = _detect_intent(question, force_notes_intent, attached, attached_docs, attached_files, attached_boards)
    detected = _notes_first(session, question, detected)
    detected, stats = chat_general.no_count(question, may_teach, *_computed_answer(session, question, detected, as_of, attached))
    found = _Found(detected=detected, asked=question, stats=stats, said=said, for_model=for_model, theirs=theirs, unsearched=skip_search)
    #: `skip_search`: the app's own reader has already answered this turn (a
    #: plan, a countdown, a quiz), so the search and the hydration of every
    #: hit (0.1 to 1 s on 300 notes) are not paid for an answer that ignores them.
    if not skip_search:
        _retrieve_ranked(session, question, found, attached, attached_notes_only, as_of, locale, composed, [*attached_docs, *attached_files, *attached_boards], widen)
    held = bool(attached or attached_docs or attached_files or attached_boards)
    chat_general.floored(session, question, found, held, as_of, widen, more)
    notes = _context_notes(session, found, attached, attached_docs, attached_files, attached_boards, as_of)
    #: Only the notes: a document or a file row has another table's id.
    _frame_matches(session, question, notes[: len(found.entries)], found.match_info, found.mode)
    if not (held or skip_search) and found.stats is None and as_of is None:
        notes = _with_sources(session, question, notes, found) + _window_documents(session, found)
    notes = chat_general.settle(question, found, notes, held, as_of, may_teach)
    config = deps.get_config()

    _log_question(session, found, question, surface)
    mark_open_category(session, attached, notes)
    return {**chat_people.with_told(session, question, _chat_payload(session, found, notes, config, as_of)), "recalled": memory.recalled_for(session, question)}  # the recall tier (L-chat-845)


def _begun(body: ChatRequest, session: Session):  # noqa: ANN202
    """The typed line put right, the ask cut from the background it was told with, and "did I write down X anywhere" read as the X it asks for, before anything reads the turn.
    A model is given the background too: "my script throws IndexError, what does that mean" is nothing without the script."""
    reading = typed_line.begin(body, session)
    by_model = chat_turn.model_may_run()
    for read in (composer_ask.plainly_kept,) if by_model and not body.composer_only else (composer_general.asked_of, composer_ask.plainly_kept):
        if not body.skill and (kept := read(body.question)) != body.question:
            body.question, body.raw_question = kept, body.raw_question or body.question
    chat_service_any.carry_on(body, user_now(deps.get_config()).date(), by_model)
    return reading


def blocking_turn(body: ChatRequest, session: Session) -> ChatResponse:
    body = chat_general.sent_on(body)
    _check_refs(session, body)
    chat_turn.keep_composer_choice(body)
    reading = _begun(body, session)
    chat_service_scope.apply(session, body)
    _apply_open(session, body)
    #: Held directives ("talk like a pirate" until stopped, `api/chat_held.py`): the stream's hook, in one piece (L-chat-407).
    said = chat_held.once(
        body, session, lambda: _held_turn(body, session).model_dump(),
        lambda text: ChatResponse(ai_response=text, raw_results=[], search_mode="command", ollama_running=False).model_dump(),
        leads=(_BUSY_CAUSE, _OFF_CAUSE, composer_choice.CHOSEN_CAUSE),
    )
    return ChatResponse(**typed_line.said_once(said, reading, body.history, composer_ack.opened))


def _held_turn(body: ChatRequest, session: Session) -> ChatResponse:
    if _composes_offline(body):
        return _composed_chat(body, session)
    prepared = _prepare(
        session,
        chat_general.stands_for(body.question, body.question, chat_general.asked_before(body), chat_turn.model_may_run()),
        body.note_ids,
        attached_notes_only=body.attached_notes_only,
        document_ids=body.document_ids,
        file_ids=body.file_ids, media_file_ids=body.media_file_ids,
        board_ids=body.board_ids, thing_refs=body.thing_refs,
        # This endpoint has no tool loop, it retrieves and answers, nothing
        # else: so every turn through it is an ask by construction.
        surface=ASK_SURFACE,
        # Row 23: the same time travel the stream takes.
        as_of=body.as_of,
        locale=body.locale, widen=body.attempt, said=chat_items.said_by(body),
        for_model=chat_turn.model_may_run(), may_teach=chat_general.may_teach(body),
    )
    #: This surface's own model, if one is set (model_manager.FEATURES).
    #: A view over the same manager, so everything downstream, the agent
    #: loop included, goes on asking for `chat_model()` and gets this
    #: surface's answer without knowing features exist.
    model_manager = one_turn_models(body, _feature_for(body))
    ollama = one_turn_provider(body)
    ollama_running = ollama.is_running()
    #: Captioned once: the capability check below reuses these rather than asking the model again.
    seen = _chat_images(session, body, model_manager, ollama)
    if (plain := _capability_response(body, session, prepared, ollama_running, seen)) is not None:
        return plain
    conversational = not intent.needs_retrieval(prepared["intent"])
    images_raw, images, image_context = seen
    mode = chat_general.mode_for(prepared["intent"], _resolve_mode(body.mode), images_raw)
    #: A counted answer *is* an answer, and it does not need a model running to
    #: be one: which is the whole point of computing it. Without this the
    #: response would carry a correct sentence and simultaneously report that
    #: nothing had been answered.
    answered = prepared["stats"] is not None or (
        (conversational or bool(prepared["notes"]) or bool(images_raw)) and ollama_running
    )
    shared = {
        "style": prepared["style"],
        "profile": prepared["profile"],
        "history": [turn.model_dump(exclude_none=True) for turn in body.history],
        "persona_prompt": writing_guides.for_turn(_resolve_persona(body.persona, session, None if body.persona_asked else body.question), body.guides, ollama, model_manager),
    }
    ai_response, ai_thinking = _chat_reply(
        body, prepared, model_manager, ollama, mode, images, image_context, shared, conversational
    )
    asked = SimpleNamespace(session=session, question=body.question, history=shared["history"], images_raw=images_raw, image_context=image_context)
    ai_response = chat_turn.checked_whole(asked, prepared, ai_response, by_model=answered)
    # Direct Q&A only: conversational replies aren't grounded in retrieved
    # notes at all (there may be none), and grounding one would attach a
    # note to a sentence that has nothing to do with it.
    sentence_grounding = (
        chat_attach.grounded(session, ai_response, prepared["notes"], search_chunks.meaning_scorer(session, deps.get_embeddings()))
        if not conversational and answered
        else []
    )
    return ChatResponse(
        ai_response=ai_response,
        ai_thinking=ai_thinking,
        raw_results=prepared["raw_results"],
        picture_alts=prepared.get("picture_alts") or {},
        picture_sizes=prepared.get("picture_sizes") or {},
        search_mode=prepared["search_mode"],
        connected_ids=prepared["connected_ids"],
        match_info=prepared["match_info"],
        when_phrase=prepared["when_phrase"],
        #: **A counted answer was not answered by a model, and must not say it
        #: was.** `answered` is true for one (see its own note above) but
        #: `answered_by` names *who* wrote the sentence, and for these the
        #: honest answer is nobody, the numbers came from rows. Naming the
        #: chat model here would put its name under a sentence it never saw,
        #: which is exactly the kind of small false claim this app cannot
        #: afford to make about its own AI.
        answered_by=(
            None
            if prepared["stats"] is not None
            else (model_manager.served_chat_model(ollama) if answered else None)
        ),
        ollama_running=ollama_running,
        sentence_grounding=sentence_grounding,
    )


def _chat_images(session: Session, body: ChatRequest, model_manager, ollama) -> tuple[list, list[str], str]:  # noqa: ANN001
    """The attached pictures, those the chat model sees, and captions for a model that cannot."""
    images_raw = _resolve_chat_images(session, body.image_media_ids)
    chat_sees_images = bool(images_raw) and _chat_model_sees_images(model_manager, ollama)
    images = [uri for _, uri in images_raw] if chat_sees_images else []
    image_context = "" if chat_sees_images else _image_caption_context(images_raw, model_manager, ollama)
    return images_raw, images, image_context


#: The app's own status lead on a composed `/chat` answer: a held directive never shapes it (`chat_held.once`).
_BUSY_CAUSE = "The AI did not answer in time, so this comes from your notes alone."
_OFF_CAUSE = "The AI is not running, so this comes from your notes alone."


def _read_to_its_end(lines: Iterator[str]) -> tuple[dict, str]:
    """A stream's last meta event and all it said."""
    meta: dict = {}
    said: list[dict] = []
    for line in lines:
        event = json.loads(line)
        if event.get("type") == "meta":
            meta = check_meta(event)  # the one shape the stream sends, read here the same way (L-chat-311)
        elif event.get("type") == "answer":
            said.append(event)
    if any(event.get("tabled") for event in said):
        meta["search_mode"] = "stats"  # read off the notebook's own tables, which needs no model
    return meta, "".join(event.get("delta") or "" for event in said).strip()


def _composed_chat(body: ChatRequest, session: Session) -> ChatResponse:
    """The non-streaming answer when no model runs: the stream's own turn (the
    composer, the counted answers, the slash commands), read to its end, under
    a line that says why (none over a count, which needs no model). It used to be an apology over the matching notes
    while the same question in the Chat tab got a composed answer (audit 1031
    AI6)."""
    req = _stream_request(body, session)
    #: This route has no tool loop, so every turn through it is an ask: logged
    #: on the Ask surface, which is what "Ask again" reads back.
    req.use_tools = False
    lead = librarian.offline_message(req.ollama)
    cause = composer_choice.CHOSEN_CAUSE if body.composer_only else _BUSY_CAUSE if lead == librarian.BUSY_MESSAGE else _OFF_CAUSE
    commanded = _guarded_slash_lines(req)
    meta, said = _read_to_its_end(commanded if commanded is not None else composer_choice.lines(body.composer_only, _stream_lines(req)))
    skip = ("ai_response", "answered_by", "ollama_running", "raw_results", "search_mode")
    fields = {k: meta[k] for k in ChatResponse.model_fields if k in meta and k not in skip}
    return ChatResponse(
        ai_response=("" if meta.get("search_mode") == "stats" else f"{cause}\n\n") + said,
        raw_results=[{"content": "", **row} for row in meta.get("raw_results") or []],  # a contact has no text, and a lean row leaves it out
        search_mode=meta.get("search_mode") or "keyword",
        ollama_running=False,
        **fields,
    )


def _model_writes(req: _StreamRequest) -> bool:
    return req.ollama.is_running() and not _app_answers(req, True)


def _stream_prepare(req: _StreamRequest) -> dict:
    """Retrieval happens INSIDE the stream, not before it: that is the whole
    latency win. Nothing before this touches the model.

    **A follow-on read against the turn before** (INBOX 725): "tell me more"
    or "the second one" means nothing searched on its own. Only for a turn the
    composer answers (Ask's From your notes, or any turn with no model), and
    only with a turn before it: a model reads the history itself, and the
    routing (`_composed`) is unchanged by it."""
    recognise.note_locale(req.body.locale)
    own = _own_window(req)
    follow = None if own else _follow_up(req)
    charted = _charted(req)
    early = charted or _app_first_events(req, follow, req.ollama.is_running())
    if early and not (charted or follow) and miscounts(req, early):
        early = None
    chat_turn_kind.person_by_kind(req, follow)
    searched, scoped, kept = chat_service_scope.read(req, follow, own)
    by_model = _model_writes(req)
    searched = chat_general.stands_for(req.question, searched, req.history, by_model, taken=(own, scoped))  # "show me an example" is the turn before's
    prepared = _prepare(
        req.session,
        searched,
        scoped or req.body.note_ids,
        force_notes_intent=_forced_notes(req, follow),
        attached_notes_only=bool(scoped) or req.body.attached_notes_only,
        document_ids=req.body.document_ids,
        file_ids=req.body.file_ids, media_file_ids=req.body.media_file_ids,
        board_ids=req.body.board_ids, thing_refs=req.body.thing_refs,
        # Asking vs requesting, decided from what the caller can already
        # do rather than from a new flag: `notes_only` is the Notes tab's
        # Ask box, and tools-off is the Chat tab's Ask mode. Anything that
        # can reach for a tool, Request mode, the palette, a skill or plan
        # run: is a request. `use_tools` is resolved above, so the saved
        # preference is accounted for and an unset flag cannot land a
        # Request turn in the chip row.
        surface=ASK_SURFACE if (req.body.notes_only or not req.use_tools) else AGENT_SURFACE,
        as_of=None if req.skill else req.body.as_of or timetravel.as_of_in(req.question or "", user_now(deps.get_config())),
        locale=req.body.locale,
        skip_search=early is not None,
        composed=_app_answers(req, req.ollama.is_running()), widen=req.body.attempt,
        said=chat_items.said_by(req.body),
        for_model=by_model, theirs=chat_general.carried(req.question, searched, req.history),
        may_teach=chat_general.may_teach(req.body, req.skill, req.use_tools),
        more=bool(req.history) and composer_dialogue.asks_more(req.question),
    )
    prepared.update(follow_on=follow, kept_frame=kept, early_events=early, charted=charted is not None, quiz_turn=_quiz_turn(early, charted))  # charted: chart_ask's reason
    return chat_pool.name_records(prepared, req.session, early)  # an app answer's notes are its records (the owner, 2026-12-13)


def _offered_open(req: _StreamRequest) -> bool:
    """"Open the note about <title>", one of the choices the app itself
    offered (`composer_suggest.reply`), is done by the app with a model up
    too: the note is named exactly, and a small model sent it to a search for
    another note's words (INBOX 1455)."""
    parsed = acts.parse(req.question or "", user_now(deps.get_config()))
    if not parsed or parsed.get("intent") != "open" or not parsed.get("about"):
        return False
    asked = _uncut(parsed["about"])
    #: A cut choice ("I had work today…") is a prefix: one offered under an
    #: older cut still names the note now called by its whole first sentence
    #: (audit 1030 Z38). Without the cut mark the title must be whole.
    cut = (req.question or "").rstrip(" ?.").endswith("…")
    return any(name == asked or (cut and name.startswith(asked)) for name in map(_uncut, _newest_titles(req.session)))


def _plan_turn(req: _StreamRequest, prepared: dict) -> _Turn:
    t = _Turn()
    t.ollama_running = req.ollama.is_running()
    if (
        prepared["intent"] == intent.ACT and t.ollama_running and req.use_tools and not req.body.notes_only
        and not _offered_open(req) and not agent_policy.size_tier(req.model_manager.chat_model()).narrow_toolbox
    ):
        #: With a model in Agent mode, an act is the agent's: its tools are the
        #: same, and it can ask and plan (decision 38 is for no model).
        prepared["intent"] = intent.NOTES
    t.composed = _composed(req, t.ollama_running)
    _note_tool_read(req, prepared, t)
    t.tools_provider = _tools_provider(req, prepared, t.ollama_running)
    t.tools_only = t.tools_provider is not req.ollama
    t.composing = _is_composing(prepared, t.composed, t.ollama_running, t.tools_only)
    t.conversational = not intent.needs_retrieval(prepared["intent"])
    req.mode = chat_general.mode_for(prepared["intent"], req.mode, req.images_raw)
    t.facts = _facts_turn(req, prepared, t)
    t.will_answer = t.facts or _will_answer(req, prepared, t)
    return t


def _prime_model_notes(req: _StreamRequest, prepared: dict, t: _Turn) -> None:
    if t.will_answer and not t.tools_only:
        _assist(req, prepared)
    if t.will_answer:
        #: B31, B32: the model reads the notes with the person's verdicts
        #: written in, as context; grounding reads them as they are.
        known = _verdicts(req.session)
        if known:
            prepared["model_notes"] = verdicts.for_model(prepared.get("model_notes", prepared["notes"]), known)


def _choose_events(req: _StreamRequest, prepared: dict, t: _Turn) -> tuple:
    """The turn's event source, and the notice to send first (or None).

    Small talk never goes near the agent: "hey" is not a request to do
    anything, and handing it a toolbox invites it to invent an errand."""
    if (early := _early_small_events(req, prepared, t.ollama_running)) is not None:
        return iter(early), None
    if t.facts:
        return _fact_events(req, prepared, t), None
    events = _first_events(req, prepared, t.ollama_running, t.tools_only)
    can_agent = (
        not t.composed
        and not prepared.get("tool_read") and prepared.get("early_events") is None  # a chart, or a quiz (L-chat-283)
        and (t.ollama_running or t.tools_only)
        and req.use_tools
        and intent.needs_retrieval(prepared["intent"])
        and not req.drew  # answered from the settings, or by the app itself (`_first_events`), which no tool reads
    )
    if not can_agent:
        #: The composer's own words, said another way each chat (L-chat-393); a model's are its own.
        return (chat_service_composed.said_events(req, events) if not t.ollama_running or t.composed else events), None
    agent_events = _agent_events(req, prepared, t.tools_provider)
    first = _first_agent_event(req, agent_events)
    if first is None or first.get("type") == "unsupported":
        # The active model can't do tool calls, plain Q&A, never a hard
        # dependency. INBOX 272 part 1: this used to be a silent `pass`, so
        # Agent mode was asked for and downgraded with nothing on screen to
        # say so or how to fix it. `first` (built in ai/agent.py) already
        # carries the remedy; the caller forwards it before the plain stream.
        return events, first
    t.agentic = True
    return chat_degrade.agent_or_notes(chain([first], agent_events), lambda: _plain_events(req, prepared, False), prepared.get("fallback_text")), None


def _a_model_wrote(req: _StreamRequest, t: _Turn) -> bool:
    """Whether the answer is a model's own words, which are the ones to check."""
    if req.drew:
        return False  # the app's own words, about itself or saying it has no forecast, checked against no note (L-general-3110)
    #: No model and no tool fallback ran: the words are the engine's, dates read from rows (L-chat-299).
    ran = t.ollama_running or t.tools_only
    return bool(t.answer_text and ran and not any(note in t.answer_text for note in (MODEL_STOPPED_NOTE, MODEL_UNBACKED_NOTE)) and t.exact_grounding is None)


def _check_model_prose(req: _StreamRequest, prepared: dict, t: _Turn) -> Iterator[str]:
    """**The model proposes, the engine decides** (CHAT_PLAN decision 53): a
    model's plain answer passes the same validators as the engine's, so a
    number or name in none of the notes it was given, nor the question, is
    said under it. The agent path checks its own (`agent.py`, H2). A model that
    stopped leaves the composed answer under MODEL_STOPPED_NOTE: the engine's
    words, not the model's."""
    if not _a_model_wrote(req, t) or not _checks_grounding(prepared, t.agentic, t.composing, t.conversational):
        return
    verdict = chat_general.own_verdict(req, prepared, t.answer_text)
    if verdict.word == own_facts.MADE_UP:
        t.answer_text = own_facts.instead(verdict)
        yield _event({"type": "answer_final", "text": t.answer_text})
        return
    t.model_checks = chat_turn.words_checked(req, prepared, t.answer_text)
    #: A question anyone could answer is answered past the notes too, which one line says; the warning stays for a claim
    #: about the notes themselves.
    mark = chat_general.own_mark(req, prepared, t)
    if mark and not chat_general.claims_a_note(t.answer_text, t.model_checks["unbacked"]):
        t.model_checks = None
        t.answer_text += f"\n\n{mark}"
        yield _event({"type": "answer", "delta": f"\n\n{mark}"})
    elif heads := own_facts.notice(verdict, t.model_checks["unbacked"]):
        t.answer_text += heads
        yield _event({"type": "answer", "delta": heads})


def _ground_final(req: _StreamRequest, prepared: dict, t: _Turn) -> tuple:
    """The rows the saved turn carries and the `grounding` event for them
    (INBOX 241). A conversational turn, or one nothing could be grounded
    against, saves an empty list, which is the truth about that answer."""
    candidates = _grounding_candidates(req.session, prepared["notes"], t.touched_note_ids)
    grounding: list[dict] = list(t.exact_grounding or [])
    if t.exact_grounding is not None or t.conversational or not candidates or not t.answer_text:
        return grounding, None
    meaning = search_chunks.meaning_scorer(req.session, deps.get_embeddings())
    grounding = ground_answer_sentences(t.answer_text, candidates, numbered=len(prepared["notes"]), meaning=meaning) or []
    #: The model's own `[Sn]` marks name rows too (L-chat-59); a document or an item is said as itself.
    grounding = chat_attach.cited_by_kind(cite_marks.with_cited(t.answer_text, grounding, prepared.get("mark_scrubber"), {n["id"] for n in candidates}), candidates)
    if not grounding:
        return grounding, unbacked(req, prepared, t)
    # A touched note is not in `raw_results`, so the client has no text to
    # name it by; the label rides on each entry.
    labels = {note["id"]: " ".join(str(note.get("content") or "").split())[:60] for note in candidates}
    for row in grounding:
        row["label"] = labels.get(row["note_id"], "")
    #: How much of the answer the notebook backs, beside which sentences it
    #: backs (CHAT_PLAN Phase 1): the threshold travels with the numbers
    #: rather than being picked again in the frontend.
    return grounding, {
        "type": "grounding",
        "sentences": grounding,
        "support": {**grounding_support(t.answer_text, grounding), **composer_story.thread_chips(candidates, grounding)},
        **({"checks": t.model_checks["findings"]} if t.model_checks else {}),
    }


def _unsaid_greeting(req: _StreamRequest, prepared: dict, t: _Turn) -> Iterator[str]:
    """A model that answered small talk with nothing at all ("hello" under an
    empty reply) leaves a blank bubble: the app's own reply stands in (Z71).
    A turn that already said what it is for (the Ask box's hint) asked no
    model, so nothing is unsaid."""
    if t.conversational and t.ollama_running and not t.answer_text.strip() and "hint" not in t.sent_kinds:
        t.answer_text = chat_general.NOTHING_SAID if prepared["intent"] == intent.GENERAL else _social_reply(req, prepared)
        yield _event({"type": "answer", "delta": t.answer_text})


def _by_the_app(t) -> bool:  # noqa: ANN001
    """Whether the app wrote the words itself, which a reopened answer has to remember."""
    return bool(t.written_by_app or t.composing or not t.ollama_running)


def _has_evidence(req: _StreamRequest, prepared: dict, t: _Turn, grounding: list) -> bool:
    """Whether the turn ends with its Evidence line: never under "hii" or "yeah" (owner 2026-12-13, 12-24), nor with nothing to show (1997)."""
    if not t.answer_text:
        return False
    #: A model handed the app's own line on one thing Atlas can do says so there (decision 75).
    if not t.conversational or grounding or (t.will_answer and _asks_capability(req, prepared)):
        return True
    return prepared["intent"] not in (intent.SMALLTALK, intent.ABOUT_APP, intent.GENERAL) and not chat_extra.only_chat(req.question)


def _settle_turn(req: _StreamRequest, prepared: dict, t: _Turn) -> Iterator[str]:
    yield from chain(_unsaid_greeting(req, prepared, t), chat_layout.settle(req, prepared, t))  # the layout is read from the words the greeting left
    yield from _trim_answer(req, t, prepared)
    yield from _check_model_prose(req, prepared, t)
    grounding, grounding_event = _ground_final(req, prepared, t)
    if grounding_event is not None:
        yield _event(grounding_event)
    yield from map(_event, model_chips(req.session, t, grounding))
    if req.body.notes_only and t.answer_text and not req.body.peek and not private_turn.active() and not chat_service_parts.inside():
        #: With no model running the app wrote every word, grounding or not: a reopened answer must not say a model did.
        _save_ask_turn(req.session, _in_full(req), t.answer_text, {**prepared, "search_mode": onebox.kept_mode(req, prepared)}, grounding, composed=_by_the_app(t))
    #: A model that wrote a counted answer's words still gets its panel and its layout
    #: (INBOX 1300 C06, L-chat-633; decision 75: the panel assists, the model leads).
    late = _late_panel(prepared, req.question, t.answer_text, t.sent_kinds)  # else the cited notes' tables and pictures as cards
    yield from map(_event, (late or chat_extra.item_cards(req.session, grounding, req.question, t.answer_text, t.sent_kinds)) + prepared["layout_events"])
    if tail := why.web_failed_tail(t.web_failed, t.answer_text):
        t.answer_text += tail
        yield _event({"type": "answer", "delta": tail})
    if _has_evidence(req, prepared, t, grounding):
        t.marks["done"] = time.perf_counter() - t.started
        yield _event({"type": "why", "lines": _why(req, prepared, grounding, t.composing, t.will_answer, t.tools_only, t.ollama_running, t.shape, t.marks, t.answer_text, t.web_failed)})
    yield _event({"type": "done"})


def _stream_lines(req: _StreamRequest) -> Iterator[str]:
    # Flush a first byte immediately. The semantic search below can be a
    # slow cold start (loading the embedding model, warming the index);
    # emitting this now means the browser's stream opens right away and
    # its "typing…" indicator keeps animating instead of looking frozen
    # while the whole request blocks (user-reported lag).
    yield _event({"type": "status", "stage": "searching"})
    started = time.perf_counter()
    #: A typed yes or no to the card that waits, model on or off: nothing else reads it (`ai/consent.py`).
    if (found := consent.read(req.body.question or "", req.history)) is not None:
        for event in card_amend.events(req.session, found["id"], found["due"]) if found["verdict"] == "when" else consent_events(req.session, found):
            yield _event(event)
        yield _event({"type": "done"})
        return
    prepared = _stream_prepare(req)
    t = _plan_turn(req, prepared)
    t.started = started
    t.marks["read"] = t.marks["searched"] = time.perf_counter() - started
    _prime_model_notes(req, prepared, t)
    yield _event(_meta_event(req, prepared, t))
    events, notice = _choose_events(req, prepared, t)
    if notice is not None:
        yield _event(notice)
    yield from _relay_events(req, prepared, t, events)
    yield from chat_turn.save_power_events(t)
    yield from _settle_turn(req, prepared, t)


def _asked(body: ChatRequest, session: Session, skill: dict | None) -> tuple:
    """The question the app reads, the name it was addressed by, and the whole
    of a question the app only read the start of (else None).

    Cleaned before anything reads it (INBOX 801): a stray backslash, a run of
    spaces, a sentence typed in capitals (`question_noise.tidy`). Everything
    that routes, searches or plans reads its first `composer_intent.PLAN_CHARS`
    characters (those passes cost words x length: 38 s for a 20,000-character
    paste); the model is given all of it (`_in_full`)."""
    head, tail = body.question[: composer_intent.PLAN_CHARS], body.question[composer_intent.PLAN_CHARS :]
    #: Filler ("errrmmm. hi") is read past before anything reads it (INBOX 1485).
    question, address = _address(skill["question"] if skill else question_noise.media_kind(question_noise.new_notes_as_newest(question_noise.drop_courtesy(question_noise.drop_filler(question_noise.tidy(head))))) or head, session, skill)
    question = recognise.spell_asked_days(question, user_now(deps.get_config()).date(), body.locale, not skill)  # W8 B18
    question = question if skill else question_uncategorised.as_category(question)
    return question, address, None if skill else (body.raw_question or (question + tail if tail else None))


def _address(question: str, session: Session, skill: dict | None) -> tuple:
    """The question and a name in address position (a `vocative.Address`,
    or None), taken off before anything reads the question, so "brotato
    what's on today" searches for today, not for brotato, and "yo
    brotatockiibidyrizzler" is a call, never a search. A skill's question
    is its own."""
    #: Keys pressed at random are not a nickname for the assistant.
    #: "thxxx" is "thx", never a nickname "Thxxx" (INBOX 1459).
    plain = question_noise.destretch(question)
    address = None if skill or intent.is_mash(question) or intent.is_test(question) else vocative.split(plain, in_notes=_in_notes(session))
    if address is None or not address.names:
        return question, None
    #: A bare word that a note holds is that note's name, not a call.
    if address.call and _in_notes(session)(address.names[0].lower()):
        return question, None
    #: A slipped word at the end of a command is the command's, not a name:
    #: "pin the dentist noe" lost "noe" as a nickname and pinned nothing (O3).
    now = user_now(deps.get_config())
    if acts.parse(question, now) is not None and acts.parse(address.question, now) is None:
        return question, None
    return address.question, address


def _stream_request(body: ChatRequest, session: Session, seen: tuple | None = None) -> _StreamRequest:
    """What one chat turn settles before it answers: the same for the stream and
    for the non-streaming route when no model runs."""
    ollama = one_turn_provider(with_dry_run(body))
    #: This surface's own model, if one is set (model_manager.FEATURES).
    #: A view over the same manager, so everything downstream, the agent
    #: loop included, goes on asking for `chat_model()` and gets this
    #: surface's answer without knowing features exist.
    model_manager = one_turn_models(body, _feature_for(body))
    history = [turn.model_dump(exclude_none=True) for turn in body.history]
    persona_prompt = writing_guides.for_turn(_resolve_persona(body.persona, session, None if body.persona_asked else body.question), body.guides, ollama, model_manager)
    mode = _resolve_mode(body.mode)
    images_raw, images, image_context = seen or _chat_images(session, body, model_manager, ollama)
    use_tools = body.use_tools if body.use_tools is not None else bool(deps.get_config().get_preference("tools_enabled", True))
    # A skill run replaces the question with the skill's own instruction: 
    # steps, values and declared tools included, and narrows the toolbox to
    # what it declared. Retrieval runs on that instruction too, so a skill
    # gets the notes its own words find rather than the ones the chip's label
    # happens to match.
    # A plan run goes down exactly the same path as a skill run, the runner
    # cannot tell them apart, which is what gives a plan the ticked steps, the
    # change list and the Undo on each without a second implementation.
    skill = _resolve_skill(body) or _resolve_plan(body)
    if (body.as_of is not None or body.continue_from) and not skill:
        use_tools = False
    question, address, full_question = _asked(body, session, skill)
    if not skill and (filled := chat_extra.slot_reply(session, question, history)) != question:
        #: A reply that filled an act's slot is that act to every reader, the typed-words readers too: "like the
        #: interesting bean note" is "Pin note 3", never a records filter "containing the interesting bean note".
        body.question = question = filled
    allowed_tools = skill["tools"] if skill else None
    if skill and skill["acts"]:
        # An action skill without tools is just a paragraph, so the route
        # insists whatever the caller asked for. The frontend now switches the
        # mode itself before it sends (INBOX 39: it announces the switch and
        # leaves it switched), so in the app this branch no longer changes
        # anything; it stays because the API is public and a caller that posts
        # `use_tools: false` with an action skill still means the skill.
        use_tools = True

    return _StreamRequest(
        body=body,
        session=session,
        ollama=ollama,
        model_manager=model_manager,
        history=history,
        persona_prompt=persona_prompt,
        mode=mode,
        images_raw=images_raw,
        images=images,
        image_context=image_context,
        use_tools=use_tools,
        skill=skill,
        question=question,
        allowed_tools=allowed_tools,
        address=address,
        full_question=full_question,
    )


def stream_lines(body: ChatRequest, session: Session) -> AsyncIterator[str]:
    """The streamed turn's NDJSON lines for `POST /chat/stream`: refs checked,
    scope and open note applied, then the turn run on a worker thread and
    stopped when the browser goes."""
    body = chat_general.sent_on(body)
    _check_refs(session, body)
    chat_turn.keep_composer_choice(body)
    if body.peek:
        body.answer_from = "notes"
    reading = _begun(body, session)
    chat_service_scope.apply(session, body)
    _apply_open(session, body)
    #: A bare "keep it short" asks the turn before again (L-chat-420), so it is read before a held directive could take it.
    body, shapes = _brief(body, again=True)
    #: Held directives ("talk like a pirate" until stopped, `api/chat_held.py`): one hook for Chat, Ask and the popup agent.
    held = chat_held.begin(body, session)
    if held is not None and held.reply is not None:
        return chat_held.replied(held)
    said = body.question
    if not shapes:
        body, shapes = _brief(body, again=False)
    with chat_directives.scope(held):
        req = _stream_request(body, session)
    req.bare = answer_brevity.bare(shapes)
    lines = chat_service_parts.run(req, body, held, _stream_request, _interactive_lines) or (answer_brevity.shaped(_answer_lines(req), shapes) if shapes else _answer_lines(req))
    lines = private_turn.stepped(chat_directives.stepped(lines, held), body.private)
    return _stop_when_gone(req, typed_line.said(chat_held.shaped(lines, held, said), reading, body.history, composer_ack.opened))


def _brief(body: ChatRequest, *, again: bool) -> tuple[ChatRequest, frozenset[str]]:
    """"Just the count", "in one line", "keep it short": taken off before the subject is read, then honoured
    (L-chat-420). `again` reads only a turn that is nothing but those words."""
    if again != answer_brevity.alone(body.question) or (again and chat_directives.reshapes(body.question)):
        return body, frozenset()
    asked, shapes = answer_brevity.read(body.question, [t.model_dump() for t in body.history])
    if asked != body.question:
        body = body.model_copy(update={"question": asked, "raw_question": None})
    return body, shapes

async def _stop_when_gone(req, lines):  # noqa: ANN001
    """The chat turn's lines, with the browser's Stop made the model's Stop (audit 1028 E3);
    the body is `chat_agent.stop_when_gone`, shared with the Guide and the writing room (L889)."""
    async for line in stop_when_gone(req.stop, lines, heartbeat=HEARTBEAT_SECONDS):
        yield line


def _interactive_lines(req):  # noqa: ANN001, ANN202
    """`_stream_lines`, marked as an interactive model call while it runs, so
    background model work waits between its calls (`core/model_gate.py`,
    ARCH-09). Entered on the first line, left when the stream ends or the
    client goes: a generator closed early still runs its `finally`."""
    #: Listed in Activity while it streams, and Stop there ends it (rule 5).
    label = "Running a skill" if req.skill else "Answering in Chat"
    with model_gate.interactive():
        yield from activity.tracked_stream(
            "generation", label, _lines_for(req), title=_run_title(req), stop_event=req.stop,
            stopped_line=activity.STOPPED_DONE, log_title=question_seal.run_log_title(_run_title(req), req.body.question),
        )


def _lines_for(req):  # noqa: ANN001, ANN202
    """A skill with no model is the composer's (O7, `_skill_lines`); every
    other turn is `_stream_lines`."""
    return _skill_lines(req) if req.skill and not req.ollama.is_running() else composer_choice.lines(req.body.composer_only, onebox.lines(req, _stream_lines, _keep_app_turn))


def _keep_app_turn(req: _StreamRequest, text: str, *, composed: bool) -> None:
    """The Ask box keeps a turn the app's help answered as it keeps any other, with no note under it."""
    if not req.body.notes_only or req.body.peek or not text.strip() or private_turn.active() or chat_service_parts.inside():
        return
    #: "app", not "command": the history panel says where a reopened answer came from (L-chat-7910).
    prepared = {"raw_results": [], "search_mode": "app", "when_phrase": "", "match_info": {}, "connected_ids": []}
    _save_ask_turn(req.session, _in_full(req), text.strip(), prepared, [], composed=composed)


def turn_lines(body: ChatRequest, session: Session) -> Iterator[str]:
    """One turn for a box that is not Chat's (the Guide's, `api/onebox_guide.py`): the same parts and the same answer, listed
    in Activity by the box that asked. Its slips are put right first, as Chat's are."""
    reading = typed_line.begin(body, session)
    req = _stream_request(body, session)
    with model_gate.interactive():
        lines = chat_service_parts.run(req, body, None, _stream_request, _lines_for) or _lines_for(req)
        yield from typed_line.said(lines, reading, body.history, composer_ack.opened)


def _answer_lines(req: _StreamRequest) -> Iterator[str]:
    """The turn's stream: a slash command's exact lines, else the full turn."""
    commanded = _guarded_slash_lines(req)
    return iter(commanded) if commanded is not None else _interactive_lines(req)


def _skill_lines(req: _StreamRequest) -> Iterator[str]:
    """**A skill with no model running** (O7, `ai/skill_composer.py`): the
    composer runs the ones whose job is a reading of the notebook, and the
    rest say they need a model, instead of a model-less runner answering the
    skill's instruction as if it were a question about the notes."""
    from tessellate.ai import skill_acts, skill_composer

    skill = req.skill["skill"]
    run = skill_composer.plan(skill, req.body.skill_inputs)
    if run is None:
        yield from _composed_lines(req, [{"type": "answer", "delta": skill_composer.needs_a_model(skill)}])
    elif run[0] == "ask":
        asked = req.body.model_copy(update={"question": run[1], "skill": None, "skill_inputs": None})
        yield from _stream_lines(with_changes(req, body=asked, skill=None, question=run[1], use_tools=False, allowed_tools=None))
    elif run[0] == "act":
        yield from _composed_lines(req, skill_acts.events(req.session, run[1], req.body.skill_inputs))
    elif run[0] == "starter":
        now = user_now(deps.get_config())
        said = starter_acts.events(req.session, run[1], {}, now, req.body.note_ids, req.history, document_ids=req.body.document_ids, board_ids=req.body.board_ids)
        yield from _composed_lines(req, said)
    else:
        yield from _composed_lines(req, [{"type": "answer", "delta": skill_composer.REPORTS[run[1]](req.session)}])

__all__ = ['composer_digest', '_resolve_plan', '_worked_out', '_from_records', '_activity', '_computed_answer', '_recall_window', '_search_notes', '_retrieve_for', '_rewind_as_of', '_placed', '_context_note', '_context_notes', '_retrieve_ranked', '_answer_voice', '_chat_voice', '_composer_voice', '_meaning_off', '_composer_embed', '_assist', 'WEB_PAGES_DEADLINE', '_web_pages', '_web_answer', '_web_events', '_notes_answer_due', '_reminder_window_args', '_tool_read_events', '_capability_response', '_welcome', '_hello_reply', '_social_reply', '_repair_reply', '_call_events', '_app_said', '_stats_events', '_exact_events', '_fact_events', '_no_notes_line', '_with_older', '_changed_line', '_with_lapsed', '_small_talk_events', '_conversational_messages', '_personal_unsearched', '_unplaced_events', '_no_notes_events', '_no_notes_answer', '_digest_for', '_told_sources', '_earlier_rows', '_compose_for', '_compose_over', '_composed_result', '_composed_grounding_event', '_with_next_step', '_composed_events', '_world_reply', '_composed_text', '_missed_events', '_asked_back_events', '_web_events_or_down', '_early_events', '_no_model_events', '_plain_events', '_pre_answer_events', '_act_events', '_act_planned_events', '_forced_notes', '_BULK_DELETE', '_this_note_said', '_extra_events', '_this_note_events', '_app_first_events', '_first_events', '_starter_events', '_spoken_act', '_exact_note_events', '_note_tool_read', '_follow_up', '_tools_provider']
