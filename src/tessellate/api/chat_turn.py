"""The streamed turn: the messages and events of a model's answer, grounding
run live over its words, the relay that folds and trims them, and the facts
of a turn.

Moved whole from `routes_chat.py` (audit AR3, gods-1101): the code is
unchanged, and `routes_chat` re-exports every name here that anything
reads, so `routes_chat._relay_events` still works. Imports run one way, down the
layer list in `routes_chat.py`'s docstring, never back to `routes_chat`.
"""

from __future__ import annotations

import logging
import re
import time
from types import SimpleNamespace
from collections.abc import Iterator
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.ai import general_ask, own_facts, prompt_echo, validate
from tessellate.ai import composer_digest, composer_lists, composer_slots, composer_talk, context, fence, intent, librarian, memory, question_noise, verdicts, why
from tessellate.ai import cite_marks, composer_digest_sentences, drafting, fact_check
from tessellate.ai import composer_dialogue, persona_vary, realise, task_routing
from tessellate.ai.answer_trim import fix_weekdays, to_last_sentence, trim_assistant_padding
from tessellate.ai.grounding import SentenceGrounder, composed_support, support as grounding_support
from tessellate.ai.ollama_client import OllamaError
from tessellate.ai.provider import SaidError
from tessellate.ai.tools._common import ONLINE_TOOLS
from tessellate.api import chat_carry, chat_degrade, chat_general, chat_named_links, chat_pool_linked, chat_ranking, chat_recent
from tessellate.api.chat_agent import _starter_read
from tessellate.api.chat_meta import lean_row
from tessellate.api.chat_pool import _Found
from tessellate.api.chat_turn_change import _asks_change
from tessellate.api.chat_request import ChatRequest, _StreamRequest, _Turn, _event, _in_full, _meta_event
from tessellate.api.chat_cited import _cited_titles, _first_cited_has_list
from tessellate.api.chat_said import _app_answers, _asks_capability, _in_notes, _tells_itself
from tessellate.core import deps, private_turn, read_counts
from tessellate.core.config import user_now
from tessellate.entry import manager
from tessellate.search import chunks as search_chunks


def _detect_intent(question: str, force_notes_intent: bool, *attachments: list) -> str:
    detected = intent.classify(question)
    #: "i wanna make a note" is the Guide's how-to for a bare question, but in
    #: the chat it is the act with nothing to say yet, and the reply asks what
    #: the note says (INBOX 1507; INBOX 1649 had taken it as a how-to).
    if detected == intent.ABOUT_APP:
        from tessellate.ai import commands

        bare = commands.read(question, clock.wall())
        if bare and bare.get("intent") in ("new_note", "reminder") and (bare.get("no_subject") or not bare.get("text", bare.get("content"))):
            return intent.ACT
    # `body.answering_agent` (Tier 1 section 4): a reply to the agent's own
    # question is about the notebook by construction, however smalltalk-shaped
    # the reply itself reads ("yes", "ok"). Attaching a note (or a document) is
    # likewise a statement that this is about the notebook, so it overrides the
    # classifier: the client already knows what the request actually is.
    if force_notes_intent or any(attachments):
        return intent.NOTES
    return detected


def _log_question(session: Session, found: "_Found", question: str, surface: str) -> None:
    if private_turn.active():
        #: A private chat is not a use of the notes and not an ask to offer
        #: again; the log line carries no words of it either.
        logging.getLogger("tessellate.chat").info("chat: %d note(s) via %s search (private)", len(found.entries), found.mode)
        return
    # Every entry this question surfaced counts as "used", written off the request
    # (`core/read_counts.py`, L-general-676) by one UPDATE that names `updated_at`, which stops
    # its `onupdate` moving the note's edit time. Reading a note is not editing it, and everything
    # keyed on the newest edit (the abbreviation glossary: every note re-read per question,
    # 40 to 130 ms) was dropped by the bump.
    used = list(dict.fromkeys(entry.id for entry in found.entries if getattr(entry, "id", None) is not None))
    read_counts.bump(used)
    manager.log_action(session, "queried", surface, detail=question)
    session.commit()
    #: The question is the person's own words, sealed in the log row; the
    #: terminal and the in-app viewer cannot be sealed, so they get its length (L-general-637).
    logging.getLogger("tessellate.chat").info(
        "chat: %d note(s) via %s search for a question of %d characters", len(found.entries), found.mode, len(question)
    )


def _chat_reply(  # noqa: ANN001
    body: ChatRequest, prepared: dict, model_manager, ollama, mode, images, image_context, shared: dict,
    conversational: bool,
) -> tuple[str, str | None]:
    """The text for `chat`: a counted answer, the Ask box's refusal to chat,
    a conversational reply, or a grounded answer, by state."""
    if prepared["stats"] is not None:
        #: **Counted, not generated.** The answer to "what are my most common
        #: tags" is a fact about rows, and `notebook_stats` has already written
        #: it as a sentence. Handing it to the model to rephrase would put a
        #: generator between the user and a number that is already exact, for
        #: nothing but style: and would make the one feature here that works
        #: with the model stopped depend on the model. So it is returned as it
        #: stands, instantly, whether or not anything is running.
        ai_response, ai_thinking = prepared["stats"]["text"], None
    elif conversational and body.notes_only and prepared["intent"] != intent.GENERAL:
        # Same rule as the streaming route: this box interrogates the
        # notebook and does not chat (§35A).
        ai_response, ai_thinking = librarian.ASK_IS_FOR_NOTES, None
    elif conversational:
        ai_response, ai_thinking = librarian.converse(
            body.question,
            prepared["intent"],
            model_manager,
            ollama,
            mode=mode,
            images=images,
            image_context=image_context, **shared,
        )
    else:
        ai_response, ai_thinking = librarian.answer(
            body.question,
            prepared["notes"],
            model_manager,
            ollama,
            mode=mode,
            images=images,
            image_context=image_context,
            # The Ask box (`notes_only`) gets the overview brief instead of
            # the chat one: see `librarian.ASK_OVERVIEW`.
            ask_overview=body.notes_only,
            **shared,
        )
    return ai_response, ai_thinking


class _NoModel:
    """The provider as one turn sees it when the person chose Without a model
    (L165): not running, so every later check composes the answer from the
    notebook, and everything else is the real provider's."""

    def __init__(self, real) -> None:  # noqa: ANN001
        self._real = real

    def is_running(self) -> bool:
        return False

    def __getattr__(self, name: str):  # noqa: ANN204
        return getattr(self._real, name)


#: Said once under an answer composed because Save power is on (CHAT_PLAN decision 61).
SAVE_POWER_LINE = "Save power is on, so this came from your notes with no model."


def save_power() -> bool:
    """Save power (decision 61): the Battery-efficient mode setting. While it is on
    a turn answers from the engine alone and says so, so no model is woken."""
    try:
        return bool(deps.get_config().get_preference("battery_efficient_mode", False))
    except Exception:  # noqa: BLE001  # no readable setting is the model's way
        logging.getLogger(__name__).debug("save_power: no readable setting", exc_info=True)
        return False


def save_power_events(t) -> Iterator[str]:  # noqa: ANN001
    """The one line a Save power turn ends with: said once, and kept in the turn's text."""
    if save_power():
        t.answer_text += "\n\n" + SAVE_POWER_LINE
        yield _event({"type": "answer", "delta": "\n\n" + SAVE_POWER_LINE})


def model_may_run() -> bool:
    """Whether a chat-side feature may call the model now: one runs and Save power is off."""
    return not save_power() and deps.get_ollama().is_running()


def keep_composer_choice(body: ChatRequest) -> None:
    """**The lasting "Composer, no model"** (L-chat-3651), put on the turn as it
    arrives, so everything after it reads one flag. A model named for this answer
    (Regenerate with) wins, and a skill or plan the person started runs on the
    model it says it needs."""
    if body.model or body.skill or body.plan:
        return
    if deps.get_model_manager().composes(chat_recent._feature_for(body)) or chat_general.is_own_example(body):
        body.composer_only = True


def one_turn_provider(body: ChatRequest):  # noqa: ANN201
    """The provider this turn talks to: the real one, or none for `composer_only` or Save power."""
    real = deps.get_ollama()
    return _NoModel(real) if body.composer_only or save_power() else real


def one_turn_models(body: ChatRequest, feature: str):  # noqa: ANN201
    """The model view this turn answers with: its surface's, or the one named."""
    manager = deps.get_model_manager().for_feature(feature)
    if body.model:
        return manager.for_model(body.model)
    picked = _model_by_task(body, feature, manager)
    return manager.for_model(picked) if picked else manager


def _model_by_task(body: ChatRequest, feature: str, manager) -> str:  # noqa: ANN001
    """The utility model for a simple turn when "Pick the model by task" is on
    (L-chat-280), else "". Off by default; a feature pinned to a model keeps it."""
    config = deps.get_config()
    if not config.get_preference("pick_model_by_task", False) or manager.feature_override(feature):
        return ""
    try:
        installed = deps.get_ollama().list_models()
    except Exception:  # noqa: BLE001  # no list is no routing, the turn goes as before
        logging.getLogger(__name__).debug("_model_by_task: no model list", exc_info=True)
        return ""
    return task_routing.pick_model(
        body.question, manager.chat_model(), str(config.get_preference("utility_model", "") or ""), installed
    )


def _composes_offline(body: ChatRequest) -> bool:
    """A turn about the notes is composed from them when no model runs; a hello
    or a question about the app is not, it keeps the plain offline greeting
    ("No model is no reason to answer a hello with an error": a hello was
    getting "this comes from your notes alone" over a welcome). A turn with
    pictures, or with a model running, goes the model's way."""
    if body.image_media_ids or (model_may_run() and not body.composer_only):
        return False
    kind = _detect_intent(body.question, False, body.note_ids, body.document_ids, body.file_ids, body.media_file_ids, body.board_ids, body.thing_refs)
    return kind not in (intent.SMALLTALK, intent.ABOUT_APP)


def _insight_level() -> str:
    """How much Atlas volunteers past the answer (CHAT_PLAN decision 73), the
    `insight_level` preference: "off", "one" line (the default) or "all"."""
    try:
        value = deps.get_config().get_preference("insight_level", "one")
    except Exception:  # noqa: BLE001  # no preference is the default
        logging.getLogger(__name__).debug("_insight_level: no preference is the default", exc_info=True)
        return "one"
    return composer_digest.insight_level(value)


def _meaning_loading() -> bool:
    """Whether a search now would read words only, the search model not
    loaded yet (the owner's 27 s first question, 2026-10-11)."""
    try:
        embeddings = deps.get_embeddings()
        cold = getattr(embeddings, "loads_cold", None)
        from tessellate.ai import embeddings as embedding_service

        if not embedding_service._package_present():
            #: Not installed never loads (E30): saying "still loading" told
            #: the person to wait for something that would not come.
            return False
        #: Only while a load is in flight: a cold model nothing loads said "still loading" for 25 minutes (L-chat-343).
        in_flight = bool(getattr(embeddings, "_warm_loading", False)) and bool(callable(cold) and cold())
        return in_flight or (embedding_service.warmup_running() and not embeddings.is_ready())
    except Exception:  # noqa: BLE001  # no backend is a state, not an error
        logging.getLogger(__name__).debug("_meaning_loading: no backend is a state, not an error", exc_info=True)
        return False


def _notes_messages(req: _StreamRequest, prepared: dict) -> list:
    return memory.with_recalled(_notes_prompt(req, prepared), prepared.get("recalled", ""))


def _cap_cut(stats: dict | None, said: list[str], cut: str | None = None) -> tuple[list[str], list[dict]]:
    """A reply the token cap cut ends at its last full sentence, not mid-word (L-chat-953), and a continued answer
    (`cut`) is heard once: the pieces as they now stand and the `answer_final` that replaces what streamed, or none."""
    text = chat_carry.heard_once(cut, said)
    whole = to_last_sentence(text) if stats and stats.get("cut_at_cap") else text
    return ([whole], [{"type": "answer_final", "text": whole}]) if whole != "".join(said) else (said, [])


def _notes_prompt(req: _StreamRequest, prepared: dict) -> list:
    return librarian.build_messages(
        f"{_in_full(req)}\n\n{req.image_context}" if req.image_context else _in_full(req),
        #: A draft reads only the notes that name whom it is to (L-chat-953).
        drafting.draft_notes(req.question or "", prepared.get("model_notes", prepared["notes"])),
        style=prepared["style"],
        profile=prepared["profile"],
        history=req.history,
        persona_prompt=req.persona_prompt,
        mode=req.mode,
        images=req.images,
        # The streaming path is the one people actually use, and it was
        # the one with no cap on how much of the notebook it sent. Same
        # budget the blocking `librarian.answer` now builds: measured
        # against the model this turn will really stream from, which is
        # the same `chat_model()` passed to `chat_stream` below.
        budget=librarian.plan_budget(
            req.model_manager.chat_model(),
            req.ollama,
            prepared["style"],
            prepared["profile"],
            req.persona_prompt,
            req.mode,
        ),
        # The Ask box's own brief on the streaming path too, this is
        # the one people actually use, so a fix only on the blocking
        # route above would be a fix nobody sees.
        ask_overview=req.body.notes_only,
    )


def _echo_cut(said: list[str], req: _StreamRequest, prepared: dict) -> tuple[list[str], list[dict]]:
    """The reply without what it read out of its own instructions (`ai/prompt_echo.py`), and the `answer_final` that says
    so. With nothing left the composed answer follows (`chat_degrade.falls_back`), or one line that says what happened."""
    text = "".join(said)
    kept = prompt_echo.without(text, req.question or "")
    if kept == text:
        return said, []
    if not kept and not prepared.get("fallback_text"):
        kept = prompt_echo.ONLY_ECHO
    return [kept], [{"type": "answer_final", "text": kept}] if kept else []


def _model_stream_events(req: _StreamRequest, prepared: dict, messages: list) -> Iterator[dict]:
    # §88.4 item 4: the same per-stage token estimate agent.py's tool
    # path now attaches to its own stats event (chars/4, no tool
    # schemas on this path by definition, see build_messages' own
    # docstring above). Computed once, not per streamed chunk.
    composition_tokens = {
        "system": len(messages[0]["content"]) // context.CHARS_PER_TOKEN,
        "history": sum(len(m["content"]) for m in messages[1:-1]) // context.CHARS_PER_TOKEN,
        "notes": len(messages[-1]["content"]) // context.CHARS_PER_TOKEN,
        "tool_schemas": 0,
    }
    if dropped := librarian.history_dropped(req.history, messages):
        #: Exchanges the window left out, for the chat's one-line notice (E57).
        composition_tokens["history_dropped"] = dropped
    if prepared.get("brief"):
        #: The notes' tokens before and after the composer cut them, so the
        #: saving is a number on every turn rather than a claim.
        composition_tokens["notes_brief"] = prepared["brief"]
    streamed_any = False
    said: list[str] = []
    stats = None
    try:
        for piece in chat_carry.pieces(req, messages):
            if "thinking_delta" in piece:
                yield {"type": "thinking", "delta": piece["thinking_delta"]}
            elif "stats" in piece:
                #: Token counts + timings for the message metadata line, held to the end so a fallback can mark them.
                stats = piece["stats"]
            else:
                streamed_any = True
                said.append(piece["content_delta"])
                yield {"type": "answer", "delta": piece["content_delta"]}
        said, cut = _cap_cut(stats, said, req.body.continue_from)
        yield from cut
        said, cut = _echo_cut(said, req, prepared)
        yield from cut
        if chat_degrade.falls_back("".join(said), prepared, req, messages):
            yield from chat_degrade.fallback_events(prepared, stats, composition_tokens, streamed_any, "".join(said))
        elif stats is not None:
            yield {"type": "stats", **stats, "composition": composition_tokens}
    except OllamaError as exc:
        # The model died mid-answer, tell the user, keep the results.
        # By construction this is reached only after the not-running
        # branches passed, so this is never "Ollama isn't running" (see
        # librarian.model_error_message's own docstring for why that
        # distinction matters).
        #
        # Logged, not just shown in the answer: reported directly: this
        # failure reached the chat bubble but never the Settings, Logs
        # viewer, since nothing here ever routed it through `logging` at
        # all. The exception is already fully described in the message
        # this yields; logging it is what makes it show up in the one
        # place the caveat at the top of CLAUDE.md says to check first.
        logging.getLogger("tessellate.chat").warning(
            "chat: model call failed for %r: %s", req.model_manager.chat_model(), exc
        )
        if prepared.get("fallback_text"):
            #: **The answer composed from the notes survives the model**
            #: (CHAT_PLAN Phase 6, the first tests: a model dying mid-answer
            #: used to leave only the error). The composed answer the page
            #: already drew as a draft is sent as the answer, under one line
            #: saying the model stopped. After some words (L122) it replaces
            #: them (`answer_final`) rather than following half a sentence.
            yield from chat_degrade.fallback_events(prepared, stats, composition_tokens, streamed_any,
                                                    why=exc.line if isinstance(exc, SaidError) else "")
            return
        prefix = "\n\n" if streamed_any else ""
        yield {
            "type": "answer",
            "delta": f"{prefix}{librarian.model_error_message(req.model_manager.chat_model(), exc)}",
            "offline": True,  # the app's failure line, as the agent's is marked: no answer to put a source line under
        }


#: An act asked in the Ask box, which looks things up: said where to do it.
def _verdicts(session: Session):  # noqa: ANN202
    """The person's word on sentences (`ai/verdicts.py`), or None when it
    cannot be read: an answer is never lost to it. None in a private chat."""
    if private_turn.active():
        return None
    try:
        return verdicts.known(session)
    except Exception:  # noqa: BLE001
        logging.getLogger("tessellate.chat").warning("chat: the verdicts could not be read", exc_info=True)
        return None


def _insight_memory(session: Session):  # noqa: ANN202
    """What the person said of insights, or None when it cannot be read: an
    answer is never lost to the learned store. None in a private chat."""
    from tessellate.ai import insights

    if private_turn.active():
        return None
    try:
        return insights.memory(session)
    except Exception:  # noqa: BLE001
        logging.getLogger("tessellate.chat").warning("chat: the insight memory could not be read", exc_info=True)
        return None


def _may_digest(prepared: dict, question: str) -> bool:
    """The digest answers unless this is a "newest notes" turn, which keeps
    the composer's: but "all the dates in my notes" reads as newest-first
    and is a computed answer (`ai/composer_lists.py`)."""
    return not str(prepared.get("search_mode") or "").endswith("recent") or composer_lists.computed_kind(question) is not None or composer_digest_sentences.shows_the_lot(question)


def _composed_support(result: dict) -> dict:
    """The support of an answer no model wrote (`grounding.composed_support`)."""
    return composed_support(result["support"], result.get("grounding") or [])


def _not_again(answer, follow, restated: bool, req: _StreamRequest) -> tuple:  # noqa: ANN001
    """`answer(follow, restated)`, asked again plainly when the follow-on's reading gave the answer
    before again: "and kyoto?" after the budget is never the budget twice (fable-composer-1110 F1)."""
    result = answer(follow, restated)
    if follow is not None and follow.fallback and persona_vary.repeats(str(result.get("text") or ""), req.history, composer_dialogue.repeats):
        follow = composer_dialogue.FollowOn(follow.fallback, follow.previous, kind="subject")
        result = answer(follow, True)
    return result, follow


def _with_frame(result: dict, follow, req: _StreamRequest, current: list, today) -> None:  # noqa: ANN001
    """The frame the answer is sent with (`composer_dialogue.turn_frame`), read from the question
    as the follow-on put it. A slot read on the note before ("how much flour") is still about that
    note's subject, so "what temperature" next is asked of the banana bread, not of "flour"."""
    result["frame"] = frame = composer_dialogue.turn_frame(follow.question if follow else req.question, result, current, today)
    before = ((req.history or [{}])[-1] or {}).get("frame") or {}
    if follow is not None:
        composer_talk.keep_subject(frame, follow.kind, before)


def _frame_events(result: dict) -> list[dict]:
    return [{"type": "frame", "frame": result["frame"]}] if result.get("frame") else []


def _checks_grounding(prepared: dict, agentic: bool, composing: bool, conversational: bool) -> bool:
    """Whether the grounding check reads this answer: a model's prose, not a
    plan, a composed line or small talk. A counted answer (`notebook_stats`,
    a worked utility) is the engine's own sentence, streamed as written: its
    numbers are counts of rows, in no note, and a heads-up that 96 was
    not in the notes read, under "You have 96 notes" was the check misreading it
    (Brief 89)."""
    return not agentic and not composing and not conversational and prepared["stats"] is None and not prepared.get("tool_read") and not prepared.get("app_first")


def _engine_answers(req: _StreamRequest, prepared: dict) -> bool:
    """Whether the app's own engine answers this turn with no model (INBOX
    801): a count, a worked utility, a read tool, an act, a starter, or notes
    the composer can quote. The Needle extra never shadows those: it picked
    search_notes with an empty query for "NOTEBOOK STATS" and "None of my
    tools fits that" for "5 + 5", which the engine answers exactly."""
    return (
        prepared["stats"] is not None
        or bool(prepared.get("tool_read"))
        or prepared["intent"] in (intent.UTILITY, intent.ACT)
        or bool(prepared["notes"])
        or _starter_read(req, False) is not None
        or _empty_recall(req, prepared)
    )


def _empty_recall(req: _StreamRequest, prepared: dict) -> bool:
    """"What did I write this week" whose window holds no note: the engine says
    nothing was written then (L-chat-299). Handed to needle, it called
    list_notes with category "this week" and listed seven old notes."""
    if prepared.get("search_mode") != "window" or prepared["notes"]:
        return False
    from tessellate.ai import composer

    planned = composer.plan(req.question or "")
    return bool(planned.window and planned.window_phrase and not planned.terms and planned.kind == "recall")


def _is_composing(prepared: dict, composed: bool, ollama_running: bool, tools_only: bool) -> bool:
    """A turn with no model, no tool fallback and notes to quote is composed in
    `_plain_events` whatever surface asked (INBOX 725): labelled so, and its
    quotes are never trimmed or re-grounded. So is one the app's own reader
    answered before any search (a plan, a countdown, the week's notes)."""
    return composed or prepared.get("early_events") is not None or (
        not ollama_running
        and not tools_only
        and prepared["stats"] is None
        and intent.needs_retrieval(prepared["intent"])
        and bool(prepared["notes"])
    )


def _will_answer(req: _StreamRequest, prepared: dict, t: _Turn) -> bool:
    """Whether a model writes this turn's prose."""
    if t.composed or prepared.get("tool_read"):
        return False
    if _tells_itself(req, prepared) or (_asks_capability(req, prepared) and _app_answers(req, t.ollama_running)):
        return False
    if prepared["intent"] in (intent.UTILITY, intent.ACT):
        return False
    if not (t.ollama_running if t.conversational else (t.ollama_running or t.tools_only)):
        return False
    return bool(prepared["notes"]) or bool(req.images_raw) or req.use_tools or t.conversational


def model_chips(session: Session, t: "_Turn", grounding: list[dict]) -> list[dict]:
    """The next steps under a model's answer (first audit F14; 26 of 30 model
    turns had none): the chips the composer puts under an answer that cites a
    note, "Open it" and "What is left in it", and any question the model's
    own words suggest (`ask_chips`). Only a model-written answer that sent no
    offer of its own, so the composer's and the engine's chips stand."""
    if not t.ollama_running or t.written_by_app or t.conversational or "offer" in t.sent_kinds or not t.answer_text:
        return []
    from tessellate.ai import ask_chips

    result = {"grounding": grounding}
    titles = [realise.in_quotes(title) for title in _cited_titles(session, result)[:1]]
    asks = [f"Open {titles[0]}", *([f"What is left in {titles[0]}?"] if _first_cited_has_list(session, result) else [])] if titles else []
    asks += [q for q in ask_chips.lift(t.answer_text) if q not in asks]
    return [{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks[:4]}}] if asks else []


def unbacked(req: _StreamRequest, prepared: dict, t: "_Turn") -> dict | None:
    """The `grounding` event of a model's answer no sentence of which a note backs: the count of none, sent like
    any other (audit 2026-12-22 b1 ai: an invented garden stood over "Sources: 6 notes" with nothing said).
    Not for an answer that says it found nothing, one the app worked out, an act, or one read from a tool that
    read no note (a reminders list is the app's own record)."""
    #: `stats` is the model's own count of tokens: without it the app wrote the words.
    if t.written_by_app or "stats" not in t.sent_kinds or t.sent_kinds & {"confirm", "act", "offer"} or ("tool" in t.sent_kinds and not t.touched_note_ids):
        return None
    if prepared["stats"] is not None or prepared.get("tool_read") or fact_check.says_nothing_found(t.answer_text, req.question or ""):
        return None
    support = grounding_support(t.answer_text, [])
    return {"type": "grounding", "sentences": [], "support": support} if support["sentences"] else None


def _uncut(title: str) -> str:
    return title.rstrip("…. ").lower()


def _find_act_facts(req: _StreamRequest, prepared: dict, planned) -> list[dict]:
    """A find said as an act ("find my gym notes", L-chat-239): its rows are facts the model words under
    the figure check, as a list is; no model, or the Ask box, keeps the act's own path."""
    from tessellate.ai import act_registry, acts

    if prepared["intent"] != intent.ACT or req.body.notes_only:
        return []
    #: "show me where the graph view is on screen" names a tool, not a find of saved views (L-chat-990).
    if act_registry.cued_tool(req.question or "") == "find_on_screen":
        return []
    parsed = acts.parse(req.question, user_now(deps.get_config()), req.history)
    return list(planned(req, parsed)) if parsed and parsed["intent"] == "find" else []


def _facts_turn(req: _StreamRequest, prepared: dict, t: _Turn) -> bool:
    """Whether a model writes this turn from the engine's exact answer (CHAT_PLAN
    decision 75; the owner, 2026-10-27: "why is it responding as the composer
    when my ai is in use??"): a count, a worked sum, the app's records or a
    read tool's rows, with a model up, on every surface but the Ask box's From
    your notes (`_composed`). Not a skill run, which reads its own way.

    Not "nothing matched" (`_no_notes_events`): the check on the model's words
    (`fact_check.keeps`) reads figures, and that answer has none. That turn has
    its own check, which reads the negative (`fact_check.says_nothing_found`,
    `chat_said._miss_events`). With tools (the popup agent, Chat's Agent
    mode) the agent has that turn and can search."""
    if not t.ollama_running or t.composed or req.skill or any(e.get("records") for e in prepared.get("early_events") or []):  # records: word for word (L-chat-627)
        return False
    if _asks_change(req.question or "") or (prepared["intent"] == intent.ACT and not prepared.get("tool_read")):
        #: "save my first note" read as the first-note count: a request to do
        #: something is never a figure to say. With tools it is the agent's,
        #: which has the tools to do it; with none it is the act's own path
        #: (`_first_events`), done rather than discussed, on every mode. A
        #: read said as an act ("list my work notes") is facts (`_note_tool_read`).
        return False
    return prepared["stats"] is not None or bool(prepared.get("tool_read"))


#: The events that begin a new prose block in the transcript. A multi-round
#: turn emits its prose in bursts with a step or a tool call between them, and
#: the client draws each burst as its own block; gluing raw deltas made "…in
#: it.I checked…", one unsplittable sentence no citation walker can find
#: (INBOX 40). Anything else (`meta`, `token`, `stats`) is bookkeeping and
#: must not break a paragraph in half.
_PARAGRAPH_BREAKS = {"thinking", "tool", "step", "plan", "result"}


def _note_kind(t: _Turn, kind: str, payload: dict) -> None:
    t.sent_kinds.add(kind)
    if kind == "grounding":
        if payload.get("exact"):
            t.exact_grounding = payload.get("sentences") or []
            t.written_by_app = (payload.get("support") or {}).get("by_model") is False
        t.shape = (payload.get("support") or {}).get("shape") or t.shape
    if kind == "answer" and "answered" not in t.marks:
        t.marks["answered"] = time.perf_counter() - t.started


def _fold_break(t: _Turn, kind: str, payload: dict) -> None:
    """Ends the paragraph; keeps a tool's call and touched notes, and cuts the words of a skill step's refused try (1222)."""
    t.in_prose = False
    if kind == "step" and payload.get("state") in ("retrying", "replanned"):
        t.answer_text = t.answer_text[: t.try_from]
    elif kind == "step" and payload.get("state") in ("running", "done"):
        t.try_from = len(t.answer_text)
    if kind == "tool":
        _fold_tool(t, payload)


def _fold_tool(t: _Turn, payload: dict) -> None:
    if payload.get("ok") is False and payload.get("tool") in ONLINE_TOOLS:
        t.web_failed = t.web_failed or str(payload.get("error") or "the web could not be reached")
    t.tools_run.append((payload.get("tool"), payload.get("arguments") or {}, payload.get("seen") or []))
    for item in payload.get("touched") or []:
        if item.get("kind") == "note" and isinstance(item.get("id"), int):
            t.touched_note_ids.append(item["id"])


def _fold_event(t: _Turn, kind: str, payload: dict, live_grounder) -> list:  # noqa: ANN001
    """Fold one event into the running answer; the live grounding rows when
    this delta could have closed a sentence."""
    if kind in _PARAGRAPH_BREAKS:
        _fold_break(t, kind, payload)
        return []
    if kind == "answer_final":
        #: The server's own replacement of what streamed (a model that died mid-answer).
        t.answer_text, t.in_prose = payload.get("text") or t.answer_text, True
        return []
    if kind != "answer":
        return []
    if t.answer_text and not t.in_prose:
        t.answer_text += "\n\n"
    delta = payload.get("delta") or ""
    t.answer_text += delta
    t.in_prose = True
    #: Only when this delta could have ended a sentence: a split of the whole
    #: answer per token is wasted work on every other one.
    if live_grounder is not None and any(ch in delta for ch in ".!?\n"):
        return live_grounder.feed(t.answer_text)
    return []


def _live_grounder(req: _StreamRequest, prepared: dict, t: _Turn):  # noqa: ANN202
    """**Grounding as the answer streams** (INBOX 320). The Ask tab numbers its
    Matching records from the answer's citations, which used to arrive in one
    event after the last token. Each completed sentence is grounded as it lands
    and the rows so far go out as `grounding_live`, which the client treats as
    provisional: the `grounding` event is still computed over the whole,
    trimmed answer. Plain answers only: an agent turn's candidates grow with
    every note a tool reads, so a live row there could name a set the final
    pass would not."""
    if t.agentic or t.conversational or t.composing or not prepared["notes"]:
        return None
    return SentenceGrounder(prepared["notes"], meaning=search_chunks.meaning_scorer(req.session, deps.get_embeddings()))


def _flush_held(marks, scrubber, t: _Turn) -> Iterator[str]:  # noqa: ANN001
    """Whatever the fence and mark scrubbers were holding back, said as one answer delta."""
    held = marks.feed(scrubber.flush()) + marks.flush()
    if held:
        t.answer_text += held
        yield _event({"type": "answer", "delta": held})


def _scrubbed_answer(payload: dict, marks, scrubber) -> dict:  # noqa: ANN001
    #: `attached` and `counts` are the server's own marks (`_said_events`), not the client's.
    kept = {k: v for k, v in payload.items() if k not in ("attached", "counts")}
    return {**kept, "delta": marks.feed(scrubber.feed(payload.get("delta") or ""))}


def _linked_records(req: _StreamRequest, prepared: dict, t: _Turn) -> Iterator[str]:
    """Matching records lists the notes a composed answer links in its words (L-chat-962): a date or command
    reader names its notes and carries no grounding row, so the column read "No matching records" beside
    an answer that named four. A second meta with every row, after the ones the search found."""
    #: Any answer, not only a composed one: a notes list or a tool read in Ask's default mode linked notes beside an
    #: empty column (L-chat-1100, 16 of 152 battery asks).
    if prepared.get("quiz_turn"):
        return  # a quiz names its own sources (L-chat-690)
    #: A reminder, a goal or a document the words name becomes a link to it, and so a record below.
    if (named := chat_named_links.link_names(req.session, t.answer_text)) != t.answer_text:
        t.answer_text = named
        yield _event({"type": "answer_final", "text": named})
    #: A tool read lists no search hits (`_meta_event`): only the notes its words link are its records.
    shown = [] if prepared.get("tool_read") else prepared["raw_results"]
    have = {row.id for row in shown if getattr(row, "kind", None) is None}
    more = chat_pool_linked.linked_rows(req.session, t.answer_text, have, shown)
    more += chat_ranking.ranked_rows(req.session, prepared["stats"], have | {row.id for row in more if getattr(row, "kind", None) is None})
    if more:
        rows = [*shown, *more]
        #: A counted answer stays "stats" with its ranked rows beside it: the rows illustrate the count,
        #: they were not what answered (the frozen smoke reads the mode, CI 156593333863).
        prepared.update(search_mode=prepared["search_mode"] if shown or prepared["stats"] is not None else "named")
        yield _event({**_meta_event(req, prepared, t), "raw_results": [lean_row(r.model_dump(mode="json")) for r in rows]})


def _noted(prepared: dict, t: _Turn) -> frozenset | set:
    """The numbers this turn's notes went out under; the app's own words cite none."""
    return frozenset() if t.composing else chat_general.noted(prepared, t)


def _relay_events(req: _StreamRequest, prepared: dict, t: _Turn, events) -> Iterator[str]:  # noqa: ANN001
    live_grounder = _live_grounder(req, prepared, t)
    #: The fence markers a small model echoes back are taken out of the answer
    #: before anything reads or saves it (`fence.AnswerScrubber`).
    scrubber = fence.AnswerScrubber()
    #: The brief's `[Sn]` sentence ids the model wrote back (L-chat-59).
    marks = prepared["mark_scrubber"] = cite_marks.MarkScrubber(prepared.get("marks") or {}, _noted(prepared, t))
    #: A composed turn ends with Next chips (INBOX 1729 a).
    closing = composer_talk.Closing(req.session, req.body.question or "", user_now(deps.get_config()).date(), t.composing or t.composed or prepared["stats"] is not None, req.history, own=lambda: chat_recent.own_asks(req.session))
    try:
        framed = False
        for payload in events:
            kind = payload.get("type")
            framed = framed or kind == "frame"
            payload = closing.see(payload, t.answer_text)
            _note_kind(t, kind, payload)
            if kind == "answer":
                payload = _scrubbed_answer(payload, marks, scrubber)
                if not payload["delta"]:
                    continue
            else:
                yield from _flush_held(marks, scrubber, t)
            live_rows = _fold_event(t, kind, payload, live_grounder)
            if kind == "tool":
                marks.noted = _noted(prepared, t)
            yield _event(payload)
            if live_rows:
                yield _event({"type": "grounding_live", "sentences": list(live_grounder.rows)})
        yield from _flush_held(marks, scrubber, t)
        yield from _linked_records(req, prepared, t)
        yield from map(_event, closing.finish(t.answer_text))
        #: A model's answer read from the framed note keeps that frame, so the next "it" is the same subject (L-chat-961).
        if prepared.get("kept_frame") and not framed:
            yield _event({"type": "frame", "frame": prepared["kept_frame"]})
    except Exception as exc:  # noqa: BLE001  # a failure partway through rather
        # than before the first event (a later skill step, say): say what
        # happened instead of the stream just stopping.
        logging.getLogger("tessellate.chat").exception(
            "%s: unhandled error mid-stream: %s",
            "skill run" if req.skill else "agent turn",
            exc,
        )
        # CodeQL: "information exposure through an exception" (#296):
        # `exc`'s own str() is untrusted and can embed a file path or
        # connection detail; same sanitiser librarian.model_error_message
        # already trusts for this exact shape.
        yield _event({"type": "answer", "delta": "\n\nThat did not work. Nothing was changed."})


def _trim_answer(req: _StreamRequest, t: _Turn, prepared: dict) -> Iterator[str]:
    """**The greeting and the sign-off come off before anything else reads it**
    (the owner, 2026-09-21). Here, not in the browser: grounding marks
    sentences by their offsets in this string, the saved turn stores it, and an
    export reads it back, so trimming anywhere else would leave three copies of
    the answer disagreeing about where sentence two starts. Not a composed
    answer: its opening line is a fixed phrase, and its quotes are the
    person's words, which no trim may touch."""
    of_the_model = not t.composing and not t.written_by_app
    trimmed = chat_general.without_made_up_links(req, prepared, t) if of_the_model else t.answer_text
    if not t.composing and prepared["intent"] != intent.SMALLTALK:
        #: "Say hello in three words": the greeting is the answer, so it stays when nothing else was said.
        unpadded = trim_assistant_padding(trimmed)
        trimmed = fix_weekdays(unpadded if general_ask.without_marks(unpadded) else trimmed)
    if of_the_model:
        prepared["numbered_cites"] = why.numbered_cites(trimmed, prepared.get("notes") or [])
        trimmed = cite_marks.without_numbers(trimmed, chat_general.noted(prepared, t))
    if trimmed != t.answer_text:
        t.answer_text = trimmed
        #: The browser has already drawn the untrimmed text, so it is sent the
        #: finished answer to replace it with. One event at the end rather than
        #: a filter on every delta: a stream that edits what it already said,
        #: token by token, flickers.
        yield _event({"type": "answer_final", "text": t.answer_text})


def _note_with_hint(note: dict) -> str:
    """A note's words plus the time words the prompt worked out for it ("in 5
    days"): the model is told those figures, so they are backed (Z69)."""
    return f"{librarian.told_of_note(note)}{librarian._written_hint(note)}"


def words_checked(req, prepared: dict, text: str) -> dict:  # noqa: ANN001
    """What a model's answer says that is in nothing it was given."""
    return validate.check_model_answer(
        text,
        [
            req.question,
            str(req.image_context or ""),
            #: The date the prompt told the model, so "today is 10 October" is backed.
            user_now(deps.get_config()).strftime("%A %d %B %Y %H:%M"),
            *(_note_with_hint(n) for n in [*prepared["notes"], *(prepared.get("model_notes") or [])]),
        ],
        question=req.question or "",
    )


def checked_whole(asked: SimpleNamespace, prepared: dict, text: str, by_model: bool) -> str:
    """An answer sent in one piece (`POST /chat`), held to what the streamed one is: a fact about the person that nothing
    read holds is replaced, one in doubt has its line, and a page the model made up is taken out."""
    if not by_model or prepared["stats"] is not None or not own_facts.is_asked_for(asked.question or ""):
        return text
    text = chat_general.without_made_up_links(asked, prepared, SimpleNamespace(answer_text=text, sent_kinds=()))
    verdict = chat_general.own_verdict(asked, prepared, text)
    if verdict.word == own_facts.MADE_UP:
        return own_facts.instead(verdict)
    return text + own_facts.notice(verdict, words_checked(asked, prepared, text)["unbacked"])


def _read_by_the_model(prepared, tools_only) -> list[dict]:
    """The notes the prompt was built from, each marked with how much of it went."""
    return [] if tools_only else prepared.get("model_notes") or prepared.get("notes") or []


def _why(req, prepared, grounding, composing, will_answer, tools_only, ollama_running, shape, marks, text="", web_failed="") -> list[dict]:
    """B30's lines for this turn (`ai/why.py`). A note the answer links is a
    note it used, whether or not retrieval or a grounding row counted it
    (audit 1028 E72: a summary read its note and said "nothing matched")."""
    linked = set(re.findall(r"\(#/notes/(\d+)\)", text or "")) | set(prepared.get("numbered_cites") or ())
    return why.lines(
        intent=prepared["intent"],
        mode=prepared.get("search_mode"),
        #: A space or a template by that name is listed, and is no note that matched ("None of your notes mention work").
        matched=sum(getattr(row, "kind", None) not in ("space", "template") for row in prepared.get("raw_results") or []),
        used=len({str(row.get("note_id")) for row in grounding if isinstance(row.get("note_id"), int)} | linked),
        when=prepared.get("when_phrase"),
        scoped=bool(req.body.attached_notes_only or req.body.note_ids),
        composed=composing,
        model=("Atlas's tools" if tools_only else req.model_manager.served_chat_model(req.ollama)) if will_answer else None,
        shape=shape,
        context=will_answer and ollama_running and _asks_capability(req, prepared),
        loading=bool(prepared.get("meaning_loading")),
        meaning_off=bool(prepared.get("meaning_off")),
        read_by=str(prepared.get("read_by") or ""),
        told_none=bool(prepared.get("raw_results")) and not prepared.get("notes"),
        marks=marks,
        web_failed=web_failed,
        sent=why.sent_say(_read_by_the_model(prepared, tools_only)),
    )


_BARE_NAME = re.compile(r"^(?:(?:what|who)(?:'s| is| was) |tell me about |about )?(?P<name>[a-z][a-z-]{2,})\??$", re.I)


def _names_a_note_word(session: Session, question: str, detected: str) -> bool:
    """"What is Atlas" and a bare "atlas" are a lookup when a note holds the
    word, not a question about the assistant that shares the name (audit 1030
    Z50): the notebook comes first."""
    if detected not in (intent.ABOUT_APP, intent.SMALLTALK) or _social_line(question):
        return False
    found = _BARE_NAME.match(" ".join((question or "").split()))
    return bool(found and _in_notes(session)(found.group("name").lower()))


def _social_line(question: str) -> bool:
    """A ping, keys pressed at random or a social turn ("test", "hi test
    test", "r u an ai??", "not what I asked"): never a lookup, a count or
    a search, even when a note holds its words (INBOX 1485)."""
    return intent.is_test(question) or intent.is_mash(question) or bool(question_noise.social_kind(question))


def _notes_first(session: Session, question: str, detected: str) -> str:
    """The intent, but NOTES for a lookup of a word a note holds and for a
    checklist's state ("what's unpacked", "what have I ticked off"), which is
    never general knowledge."""
    return intent.NOTES if _names_a_note_word(session, question, detected) or composer_slots.asks_state(question) else detected
