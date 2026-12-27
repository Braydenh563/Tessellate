"""Split out of `chat_service.py` so that file stays under its size line: the ordered first events of a streamed turn: early, no-model, plain, act, app-first and starter events.

Moved whole, behaviour unchanged. Names tests patch on `chat_service` are
read back through `_cs()` at call time so the patch still takes effect.
"""
from __future__ import annotations

import sys
import logging
import re
from collections.abc import Iterator
from dataclasses import replace


from tessellate.ai import activity, composer, composer_unplaced, note_language, composer_compose, composer_digest, composer_digest_sentences, composer_suggest, composer_web, composer_lists, personal
from tessellate.ai import composer_chat, composer_dialogue, composer_study, composer_talk, said_where, setting_asks
from tessellate.ai import briefing, capability, private_asks
from tessellate.ai import (
    acts,
    intent,
    starter_acts,
    tool_fallback,
)
from tessellate.api import chat_bare_language, chat_by_name, chat_extra, chat_general, chat_items, chat_pool, chat_service_retrieve
from tessellate.api import chat_service_any, chat_service_scope, chat_service_told, chat_service_walk, onebox, study_review
from tessellate.entry import study_sets
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.api.chat_attach import _attached_notes
from tessellate.api.chat_request import _StreamRequest, _Turn, take_up_offer, _composed
from tessellate.api.chat_web import _torn_events, _link_events, _web_allowed, _web_first, _web_pref_on
from tessellate.api.chat_agent import run_card_events, _starter_read
from tessellate.api.chat_said import acts_on_listed_task, _app_answers, _capability_answer, _chart_line, _current_notes, _diagram_events, _newest_titles, _reply_seed, _suggest_events
from tessellate.api.chat_turn import _find_act_facts, _asks_change, _engine_answers, _model_stream_events, _notes_messages

from tessellate.api.chat_service_assist import _composer_voice, _tool_read_events
from tessellate.api.chat_service_offline import _persona, _app_said, _conversational_messages, _exact_events, _no_notes_events, _small_talk_events, _unplaced_events
from tessellate.api.chat_service_composed import _to_do_events, _composed_events, _composed_grounding_event, _web_chip, _web_events_or_down, _world_reply


def _cs():  # noqa: ANN202
    """`chat_service` read at call time, from `sys.modules` (it imports this module, so no import statement points back)."""
    return sys.modules["tessellate.api.chat_service"]




def _early_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list | None:
    """The events for what is answered before any note is read: a diagram, the
    web when no note answers, banter."""
    bare = not ollama_running and not req.images_raw
    if bare and (drawn := _diagram_events(req, prepared)) is not None:
        return drawn
    #: A question the chart route draws ("chart my notes by category") is not
    #: a search for the word "chart": the line says what the chart shows, so
    #: the two halves agree (audit 1031 AI7). Only when a chart is asked for
    #: by name: a plain count ("how many notes about soup") is the counted
    #: answer's.
    charted = _chart_line(req) if _app_answers(req, ollama_running) and not req.images_raw else ""
    if charted:
        return [{"type": "answer", "delta": charted}]
    if _web_first(req, prepared) and bare and _web_allowed(req):
        #: No note answers, no model runs, and web search is on: the web's
        #: own sentences, cited by address (decision 37).
        down = _web_events_or_down(req, req.question)
        if down:
            return down
    if bare and composer_unplaced.jibe(req.question or ""):
        #: A jibe is banter even when a note holds the word "mum" (audit 1031 C21).
        return _unplaced_events(req)
    return _torn_events(req, prepared) if bare else None


def _not_a_miss(req: _StreamRequest) -> list | None:
    """With no note found and no model: the app's help, a to-do list, or a question about the world said as one. A year
    in it ("who won the world cup in 1998") had it searched as a day of the notes and missed."""
    if (events := onebox.instead_of_a_miss(req) or _to_do_events(req)) is not None:
        return events
    said = _world_reply(req, {}, missed=True, follow=None) if onebox.of_neither(req) else ""
    return [{"type": "answer", "delta": said}, *_web_chip(req)] if said else None


def _no_forecast(req: _StreamRequest) -> list | None:
    """The weather, with web search off: no note and no model knows it, and a small model makes a forecast up."""
    if not onebox.of_neither(req) or _web_pref_on() or req.images_raw or not personal.asks_the_weather(req.question or ""):
        return None
    req.drew.add("neither")
    return [{"type": "answer", "delta": personal.WEATHER_REPLY}, *_web_chip(req)]


def _no_model_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list | None:
    """The events for a notes question the app answers itself (web, nothing
    found, or composed), or None when a model streams the answer."""
    if (early := _early_events(req, prepared, ollama_running)) is not None:
        return early
    if not prepared["notes"] and not req.images_raw:
        return (None if ollama_running else _not_a_miss(req)) or _no_notes_events(req, ollama_running, prepared)
    if _composed(req, ollama_running) or not ollama_running:
        return _composed_events(req, prepared, ollama_running)
    return None


def _plain_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> Iterator[dict]:
    """The pre-Wave-G behaviour: stream a grounded answer, no tools."""
    exact = _exact_events(req, prepared, ollama_running)
    if exact is not None:
        yield from exact
        return
    if not intent.needs_retrieval(prepared["intent"]):
        # Small talk: no notes, no grounding, no "I couldn't find any
        # notes matching that" in reply to "hey".
        own = _small_talk_events(req, prepared, ollama_running)
        if own is None:
            messages = _conversational_messages(req, prepared, ollama_running)
    else:
        own = _no_model_events(req, prepared, ollama_running)
        if own is None:
            if prepared.get("preview"):
                #: The composed answer at once, while the model writes its own;
                #: the client draws it as a draft and the model's first token
                #: replaces it (`_assist`).
                yield prepared["preview"]
            messages = _notes_messages(req, prepared)
    if own is not None:
        yield from own
        return
    yield from _pre_answer_events(req, prepared)
    yield from chat_general.taught(prepared["intent"], chat_general.held(req, prepared, _model_stream_events(req, prepared, messages)), req.question or "")


def _pre_answer_events(req: _StreamRequest, prepared: dict) -> list[dict]:
    """**What the composer says before a model, offered to the model's turn**
    (K26, the owner: "the ai should be able to do just as much"): the personal
    digest ("where do I live"), a place in the app, a capability, drawn as a
    card above the AI text and never in place of it. Ask box only, where the
    card is drawn; a counted answer never gets here (`_exact_events`)."""
    if not req.body.notes_only or req.body.peek:
        return []
    try:
        said = _app_said(req, prepared, True)
        if said is None:
            #: Only the personal digest: `composer_digest` answers nearly every
            #: question, so as a card it would repeat the composed answer.
            own = personal.answer(req.question, lambda: personal.notes_of(req.session), user_now(deps.get_config()).date())
            said = [{"type": "answer", "delta": own["text"]}] if own else None
    except Exception:  # noqa: BLE001  # the model answers on its own
        logging.getLogger("tessellate.chat").exception("chat: the pre-answer card failed")
        return []
    if not said or said[0].get("type") != "answer":
        return []
    offer = next((e["offer"] for e in said if e.get("type") == "offer"), None)
    return [{"type": "panel", "panel": "pre_answer", "text": said[0]["delta"], **({"offer": offer} if offer else {})}]


def _two_acts_events(req: _StreamRequest, prepared: dict) -> Iterator[dict] | None:
    """Two acts in one sentence: the first runs through the usual card, the second is named and offered (L-chat-532)."""
    from tessellate.ai import two_acts

    two = None if req.offer_yes else two_acts.split(req.question)
    now = user_now(deps.get_config())
    #: "... and pin it" reads alone as nothing: what it points at is the first act's note.
    if not (two and acts.parse(two[0], now, req.history) and (two_acts.points_back(two[1]) or acts.parse(two[1], now, req.history))):
        return None

    def run() -> Iterator[dict]:
        yield from _act_events(replace(req, question=two[0]), prepared)
        yield {"type": "answer", "delta": "\n\n" + two_acts.not_done_line(two[1])}
        yield {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [two[1][:1].upper() + two[1][1:]]}}

    return run()


def _act_events(req: _StreamRequest, prepared: dict) -> Iterator[dict]:
    """An act with no model (CHAT_PLAN decision 38), through the act registry
    (`ai/acts.py`, decision 53): the line that says what it does, then its
    card. Every act waits for Confirm or a typed yes (`POST /chat/command/run`). An
    object that is not one note is asked about, never guessed. Ask is a
    client too (L-chat-392): it runs the act in place, with the same card."""
    from tessellate.ai import act_registry

    if (both := _two_acts_events(req, prepared)) is not None:
        yield from both
        return
    parsed = req.offer_act or acts.parse(req.question, user_now(deps.get_config()), req.history)
    app_verb = act_registry.app_verb(req.question) if parsed is None else None
    if app_verb:
        yield {"type": "answer", "delta": act_registry.app_verb_line(app_verb)}
        return
    if parsed is None:
        yield {"type": "answer", "delta": acts.capability_line()}
        return
    if parsed["intent"] == "reminder" and not parsed.get("time_given") and not parsed.get("on_list"):
        #: Asked once, never guessed as tomorrow at 9 (decision 50); the
        #: reply's time fills it (`reading._follow_slot`).
        from tessellate.ai import commands, personal, reminder_dates

        found = None if parsed.keys() & {"ask", "impossible", "unreadable"} else reminder_dates.ask_line(personal.notes_of(req.session), req.question, str(parsed.get("said") or parsed.get("text") or ""), user_now(deps.get_config()))
        yield {"type": "answer", "delta": found or commands.ask_when_for(parsed)}
        return
    yield from _act_planned_events(req, parsed)


def _act_planned_events(req: _StreamRequest, parsed: dict) -> Iterator[dict]:
    """The preview of a parsed act: the line and the card that waits for Confirm
    or a typed yes (`ai/consent.py`); no act runs before one."""
    if parsed.get("chat") == "this chat" and req.body.chat_id:
        parsed = {**parsed, "chat": str(req.body.chat_id), "open_chat": True}  # the page names the open chat (L-chat-346)
    if req.body.notes_only and parsed["intent"] in ("chat_rename", "chat_pin"):
        parsed = {**parsed, "in_ask": True}  # Ask has no chat of its own (L-chat-3242)
    if parsed["intent"] == "study_open" and parsed.get("kind") == "deck" and (said := _deck_review_events(req, parsed)):
        yield from said
        return
    planned = acts.preview(req.session, parsed, req.body.note_ids)
    #: "Do I have anything on the boiler": a reminder of that name (L-general-3050).
    by_name = chat_by_name.events(req, None, composer._words, composer_unplaced.unplaced) if planned.get("missed") else None
    yield from by_name or _planned_events(req, parsed, planned)


def _planned_events(req: _StreamRequest, parsed: dict, planned: dict) -> Iterator[dict]:
    """The planned act's steps, its line and what follows it."""
    card = planned.get("card")
    #: The steps come first and fold up as the answer starts, the order a
    #: model's run shows (owner, 2026-10-12: the steps sat under the result).
    if planned.get("tool") and not card:
        yield planned["tool"]
    #: How Confirm words the run, as the composer would have said it (kept on the server with the card).
    mood = composer_compose.mood_of(req.question or "", voice=_cs()._chat_voice(req), seed=_reply_seed(req)[1], intent="act")
    say = {"mood": mood, "intent": parsed["intent"]}
    if card and req.offer_yes and not planned.get("duplicate"):
        #: A bare yes to an offer (a chip, "Shall I remind you ...?"): the offer was the proposal
        #: and the yes is the consent, so it runs now with Undo and no second card.
        for event in run_card_events(req.session, card["label"], card["steps"], card["skipped"], say):
            yield event
        return
    yield {"type": "answer", "delta": planned["line"]}
    yield from _planned_tail(planned, parsed, card, say)


def _planned_tail(planned: dict, parsed: dict, card: dict | None, say: dict) -> Iterator[dict]:
    """What follows an act's line: its Confirm card, the buttons for what the name matched, or the page it opens."""
    if card:
        yield {**card, "_say": say}
    elif planned.get("asks"):
        #: Which of two things the name met: a button for each (L-chat-501).
        yield {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": planned["asks"][:4]}}
    elif planned.get("open"):
        #: A button per thing the name matched, drawn as a reply panel (reply-kit.js `replyOpenPanel`).
        from tessellate.ai import open_acts

        yield open_acts.panel(parsed, planned["open"])
    elif planned.get("navigate"):
        from tessellate.ai import place_acts

        yield place_acts.event(planned)


def _deck_review_events(req: _StreamRequest, parsed: dict) -> list[dict] | None:
    """"Review my flashcards": the one saved deck runs in place, a card at a time; with several, which one, as chips
    (L-chat-421). None when none is saved or the run cannot start, so the act's own line says so."""
    from tessellate.ai import app_acts

    held = app_acts.saved_decks(req.session, str(parsed.get("name") or ""))
    if len(held) > 1:
        return [{"type": "answer", "delta": f"You have {len(held)} saved flashcard decks. Which one?"},
                {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [line for _, line in held[:4]]}}]
    if not held:
        return None
    found = chat_extra.events(
        req.session, held[0][1], req.history or [], now=user_now(deps.get_config()).replace(tzinfo=None), seed=_reply_seed(req)[1],
        open_ids=[], asked=held[0][1], ask=bool(req.body.notes_only), voice=_cs()._chat_voice(req),
    )
    return study_sets.keep(req.session, found) if found else None


def _forced_notes(req: _StreamRequest, follow: object) -> bool:
    """A turn that is about the notebook whatever its words read as: a reply
    to the agent's question, a follow-on, and, in Ask, "list my work notes"
    (an act in Chat, the question it is here: the listing is the answer,
    CHAT_PLAN Phase 6 P12)."""
    if req.body.answering_agent or follow is not None:
        return True
    if not req.body.notes_only:
        return False
    from tessellate.ai import open_acts

    if open_acts.read(req.question or ""):
        return False  # "show me the test board" is the open act's, not a listing of notes
    if composer_lists.computed_kind(req.question) is not None or composer_digest_sentences.shows_the_lot(req.question):
        return True
    #: "summarise my gym notes": a look-up, and Ask is where look-ups are
    #: answered, so it is read as the question it is (1324). A find is
    #: listed in `_act_events`.
    parsed = acts.parse(req.question, user_now(deps.get_config()))
    return bool(parsed and parsed["intent"] == "summarise")


#: "delete everything", "wipe all my notes": a request the app never does in
#: one step, answered with the way it can be done (1324: it was answered with
#: a quote of the first notes that said "everything").
_BULK_DELETE = re.compile(
    r"^(?:please |pls )?(?:delete|erase|wipe|remove|clear|bin|trash)(?: out)? (?:everything|all(?: of)?(?: (?:my|the))?(?: notes| entries| data| stuff)?|every note|my (?:whole )?notebook)[?.!]*$",
    re.I,
)


def _last_frame_lead(req: _StreamRequest) -> list[int]:
    """The note the last answer led with: "when did I write it" right after an answer means
    that note, never "which note do you mean" (L-chat-329)."""
    return [i for i in chat_service_scope.last_frame(req).get("note_ids") or [] if isinstance(i, int)][:1]


def _this_note_ids(req: _StreamRequest) -> tuple[list, bool]:
    """The note "this note" means (attached, open, else the last answer's lead) and whether one is attached or open."""
    attached = bool(req.body.note_ids or req.body.open_note_id)
    return req.body.note_ids or ([req.body.open_note_id] if req.body.open_note_id else []) or _last_frame_lead(req), attached


def _of_the_last_answer(req: _StreamRequest) -> bool:
    from tessellate.ai import composer_this

    asked = req.question or ""
    return composer_this.asks_when_it_is(asked) or composer_dialogue.asks_how_far_off(asked, req.history)


def _this_note_said(req: _StreamRequest) -> str | None:
    """"When did I make this note?" with one note attached or open: said from
    that note's own record, no other note read (INBOX 1461, `composer_this`)."""
    from tessellate.ai import composer_this

    ids, attached = _this_note_ids(req)
    if not ids and not req.history and composer_this.asks_the_other(req.question or ""):
        return composer_this.WHICH_ONE
    if not composer_this.kind(req.question or "") or len(ids) > 1:
        return None
    if not attached and _of_the_last_answer(req):
        return None  # "when is it" after an answer follows that answer's subject; only a note attached or open is "it" (L-chat-982)
    if not ids:
        #: "This note" with none attached or open: asked, never the week's list. After an answer, a "this note"
        #: question is a follow-on about what that answer was of (L-chat-1895), so the follow-on reader has it.
        return None if req.history else composer_this.NOTHING_ATTACHED
    found = _attached_notes(req.session, ids)
    return _this_note_answer(req, found[0], attached) if found else None


def _this_note_answer(req: _StreamRequest, entry, attached: bool = True) -> str | None:  # noqa: ANN001
    """The attached note's own record said, unless it names a day and "when is it" asks for that day."""
    from tessellate.ai import composer_this
    from tessellate.ai import when as when_words

    now = user_now(deps.get_config())
    if not attached and composer_this.kind(req.question or "") == "length" and composer_this.names_a_length(entry.content or ""):
        return None  # "how long is it" after the trip asks for its days, not the note's words (audit 1222)
    if composer_this.asks_when_it_is(req.question or "") and any(re.search(r"\d", p) for _s, _e, p in when_words.find(entry.content or "")):
        return None  # a note that names a day answers "when is it" with that day (open_note_answer), not with when it was written
    return composer_this.answer(req.question, entry.content or "", *composer_this.local(now, entry.created_at, entry.edited_at), now.date())


def _of_the_table(req: _StreamRequest, tables) -> bool:  # noqa: ANN001
    history = req.history or []
    above = tables.latest(history, str((history[-1] or {}).get("answer") or "")) if history else None
    return bool(above) and tables.answer(above, req.question or "") is not None


def miscounts(req: _StreamRequest, events: list[dict]) -> bool:
    """**One question, one number** (owner, 2026-12-22): a reader of its own said a count that is not the shared one
    ("You made no images this year" with three added), so the turn goes to the shared count (`_counted`).
    "How many words in total" under a table is of that table."""
    from tessellate.ai import composer_working_table, stats_say

    if req.skill or req.images_raw or req.body.as_of or req.body.note_ids or _of_the_table(req, composer_working_table):
        return False
    if any(e.get("tabled") for e in events):
        return False  # the shared count itself: `query_answer`, which the Statistics page asks too

    counted = chat_service_retrieve._counted(req.session, req.question or "")
    return counted is not None and counted.value is not None and not stats_say.states("".join(str(e.get("delta") or "") for e in events), counted.value)


def _extra_events(req: _StreamRequest, follow) -> list[dict] | None:  # noqa: ANN001
    """`chat_extra`'s readers (a study, a plan, a sum) on this turn."""
    found = chat_extra.events(
        req.session, follow.question if follow else req.question, req.history or [], now=user_now(deps.get_config()).replace(tzinfo=None),
        seed=_reply_seed(req)[1], open_ids=[i for i in [req.body.open_note_id, *req.body.note_ids] if i],
        follow_kind=follow.kind if follow else "", said=follow.said if follow else "",
        #: The answer to "which note?" was turned into its act (`chat_extra.slot_reply`); the typed words ("like the
        #: bean note") would be read again as a "like" filter here, so that turn reads the act, not the typing.
        asked="" if composer_suggest.pending_kind(req.history or []) else req.body.question, ask=bool(req.body.notes_only),
        voice=_cs()._chat_voice(req), bare=getattr(req, "bare", ""), as_of=bool(req.body.as_of),  # the tables are of today
    )
    #: A quiz or deck made this turn is kept in the Library (L-chat-285).
    return study_sets.keep(req.session, found) if found else found


def _this_note_events(req: _StreamRequest) -> list[dict] | None:
    said = _this_note_said(req) or _soon_said(req) or chat_service_scope.no_such_note(req)
    if not said:
        return None
    #: Said of the note the last answer led with: the frame stays, so the next "it" is that note too.
    frame = chat_service_scope.last_frame(req) if not (req.body.note_ids or req.body.open_note_id) else {}
    return [{"type": "answer", "delta": said}, *([{"type": "frame", "frame": frame}] if frame else [])]


#: "is it soon", "how long until it": the day the last answer named, counted from today.
_SOON = re.compile(r"^(?:and |so )?(?:is (?:it|that) (?:soon|close|coming up|far(?: off| away)?)|how (?:long|many days|far) (?:is it )?(?:until|till|to|away is) (?:it|that))[?.!\s]*$", re.I)


def _soon_said(req: _StreamRequest) -> str | None:
    from tessellate.ai import composer_this

    if not _SOON.match((req.question or "").strip()):
        return None
    lead = _last_frame_lead(req)
    #: The day may have been named a turn or two back about the same note ("where is it" said
    #: the date, "what should I bring" did not).
    frames = [t.get("frame") for t in reversed((req.history or [])[-4:]) if isinstance((t or {}).get("frame"), dict)]
    days = next((f["dates"] for f in frames if lead and f.get("dates") and f.get("note_ids", [])[:1] == lead), [])
    return composer_this.how_soon(str(days[0]), user_now(deps.get_config()).date()) if days else None


def _quiz_said(events: list[dict]) -> bool:
    """Whether the study reader's events are the quiz flow's (a question, a
    score, an ask for a source or a deck), not an older reader's answer to a
    message that only looked like a reply."""
    said = "".join(str(e.get("delta") or "") for e in events if e.get("type") == "answer")
    #: A deck is cards, whatever its opener says ("12 cards across 4 notes" held none of the words below).
    if "**Q:**" in said and "**A:**" in said:
        return True
    return any(k in said for k in ("**Quiz on ", "Quiz finished", "flashcards", "cards from", "a tag or", "a tag, or", "tag or note", "category or a note", "category or note", "quiz yet", "to study from", "to retry", "**Flashcards from ", "Deck done", "enough to work with", "enough in it", "Say yes "))


def _quiz_turn(early: list | None, charted: list | None) -> bool:
    """A quiz question draws on no note the way an answer does: an attached
    note must not put a "Sources" line on one question (L-chat-306)."""
    return early is not None and charted is None and _quiz_said(early)


def _quiz_events(req: _StreamRequest, follow, ollama_running: bool) -> list[dict] | None:  # noqa: ANN001
    """A quiz is the app's own flow with a model up too (decision 82): its
    deck comes from the notes and its state rides in the dialogue, so a model
    never counts notes for "quiz me" (L-chat-283)."""
    typed = req.question
    #: "Quiz me on accounting" over notes that write ACC2100 only (L-chat-3670); the words saved stay.
    req.question = chat_pool._as_unit(req.session, typed or "")
    try:
        if req.skill or not composer_study.owns(req.question, req.history or []):
            return None
        found = _extra_events(req, follow)
    finally:
        req.question = typed
    return found if found is not None and (not ollama_running or _quiz_said(found)) else None


def _model_on_events(req: _StreamRequest, question: str) -> list[dict] | None:
    """The app's answer when a model runs: an open act, a records question, a kind listed or found."""
    #: An open act that names a thing is done, model or none (decision 75, L-chat-313): a model read
    #: 'Open “Lecture notes”' as a question and answered from the notebook, opening nothing.
    now = user_now(deps.get_config()).replace(tzinfo=None)
    if req.body.note_ids:
        return None
    if (held := starter_acts.read(question)) and held[0] in starter_acts.APP_HELD:
        return list(_starter_events(req, held))
    if req.skill:  # "list my diagrams" picks the diagram skill, yet asks for the list (lane P)
        return chat_extra.kinds_events(req.session, question, now, finds=False)
    #: A question over the records is the records' answer, the model's facts word for word (L-chat-627).
    #: Then a board, document, image, file or recording listed, picked or found (lane P), model or none.
    #: A plain count is written by the model from the figure it is handed (`chat_service_retrieve._counted`).
    figure = chat_service_retrieve._counted(req.session, req.body.question or question)
    return ((None if req.body.open_note_id or req.body.as_of or figure else chat_extra.table_events(req.session, req.body.question or question, req.history, now, model_up=True))
            or chat_extra.record_events(req.session, question, now=now, bare=getattr(req, "bare", ""), ask=bool(req.body.notes_only), model_up=True)
            or chat_extra.kinds_events(req.session, question, now) or chat_extra.open_events(req.session, question) or _focus_events(req)
            or chat_extra.worked_events(req.session, question, now))


def _focus_events(req: _StreamRequest) -> list[dict] | None:
    """"What room?" right after an answer: the framed note's own place, amount or sentence (L-chat-938), model or none."""
    from tessellate.ai import ask_events

    typed = req.body.question or ""  # as typed: a follow-on reading may have rewritten `req.question`
    #: A note the user attached is what the turn is about; one a follow-on reading bound is the framed note itself.
    attached = [i for i in req.body.note_ids or [] if i not in (chat_service_scope.last_frame(req).get("note_ids") or [])]
    now = user_now(deps.get_config()).replace(tzinfo=None)
    found = None if attached else ask_events.events(req.session, typed, req.history, now, composer._words, composer_dialogue.judged_frame)  # noqa: SLF001
    #: A day the answer named is the frame's, as a composed answer's is: "is it soon" counts from it.
    days = composer_dialogue._frame_days(found[0]["delta"], now.date()) if found else []
    return [{**e, "frame": {**e["frame"], "dates": days}} if days and e["type"] == "frame" else e for e in found] if found else None


def _quiz_or_topic_events(req: _StreamRequest, follow, ollama_running: bool) -> list[dict] | None:  # noqa: ANN001
    """A quiz, or the graph's topics: exact data, said the same with a model or none (lane Q, decision 75).
    "Brief me" writes the briefing here, in the chat, where it is stored with the conversation (L-chat-870)."""
    if briefing.asked(req.question or "") and not follow:
        return [{"type": "answer", "delta": briefing.on_request(req.session, user_now(deps.get_config()))}]
    if study_review.asked(req.question or "") and not follow and (due := study_review.events(req.session, user_now(deps.get_config()).date(), req.question or "")) is not None:
        return due
    quiz = _quiz_events(req, follow, ollama_running)
    if quiz is not None or req.skill:
        return quiz
    return chat_extra.topic_events(req.session, req.question or "") or _still_open_events(req)


def _still_open_events(req: _StreamRequest) -> list[dict] | None:
    """What is still open for a name, unless the question is about a note in hand or another day."""
    if req.body.note_ids or req.body.open_note_id or req.body.as_of:
        return None
    return chat_extra.open_item_events(req.session, req.question or "", now=user_now(deps.get_config()).replace(tzinfo=None))


def _kept_or_walked(req: _StreamRequest, ollama_running: bool) -> list[dict] | None:
    """The line a no to an offer is answered with, what is said of private notes, else the next step of a walk."""
    if req.offer_line and _app_answers(req, ollama_running):
        return [{"type": "answer", "delta": req.offer_line}]
    question = req.question or ""
    return private_asks.events(req.session, question, req.body, composer_digest_sentences.about_this(question)) or chat_service_walk.events(req)


def _of_what_is_held(req: _StreamRequest) -> bool:
    """"When is it due" with a document or a reminder attached: the readers over the notebook know only the open note, and
    answered with the fortnight's agenda (L-general-5504)."""
    from tessellate.ai import attached_ask

    body = req.body
    return bool(body.document_ids or body.file_ids or body.media_file_ids or body.board_ids or body.thing_refs) and attached_ask.points(req.question)


def _held_or_open_events(req: _StreamRequest, follow) -> list[dict] | None:  # noqa: ANN001
    """What stands in what is attached, in the open note, in what the talk is on, then in the notebook's own readers."""
    found = chat_items.standing(req.session, req.body.thing_refs, req.question or "") or _this_note_events(req)
    #: A question plainly about the app, asked first, leans on no answer: the notes are not read for one (L-general-3110).
    found = found or (None if onebox.first_of_the_app(req) else _focus_events(req))
    return found if found or _of_what_is_held(req) else _extra_events(req, follow)


def _general_events(req: _StreamRequest, follow, *, at_once: bool = False) -> list[dict] | None:  # noqa: ANN001
    """A request about anything, answered by the app itself (`chat_service_any`, L-chat-8402). Someone who chose their notes
    over a running model asked for the notes alone."""
    if req.body.answer_from == "notes" and req.ollama.is_running():
        return None
    now = user_now(deps.get_config())
    return chat_service_any.events(req, now, _reply_seed(req)[1], follow=follow, web=_web_allowed(req), at_once=at_once)


def _unopened_link_events(req: _StreamRequest, link: str | None) -> list[dict] | None:
    """A link to open with a model up and no tool that could: the model was asked about the notes instead (L-general-720)."""
    opens = link and composer_web.opens_link(req.question or "") and not (req.use_tools and _web_allowed(req))
    return _link_events(req, link) if opens else None


def _open_ended_events(req: _StreamRequest, question: str) -> list[dict]:
    """"do smth cool", "open a note": what was meant is asked, with choices. "Pin my note" with one attached names its
    note, so that act's card is drawn ("Which note?" was asked over it)."""
    parsed = acts.parse(question, user_now(deps.get_config())) if req.body.note_ids else None
    if parsed and parsed.get("these"):
        return list(_act_planned_events(req, parsed))
    return _suggest_events(composer_suggest.reply(req.question, _newest_titles(req.session), seed=_reply_seed(req)[1]))


def _app_owned_events(req: _StreamRequest, follow, ollama_running: bool) -> list[dict] | None:  # noqa: ANN001
    """What is the app's to answer with a model or none: a step of a walk, a quiz, a job told as done."""
    for found in (lambda: _kept_or_walked(req, ollama_running), lambda: _quiz_or_topic_events(req, follow, ollama_running),
                  lambda: None if req.skill else chat_service_told.done_events(req)):
        if (events := found()) is not None:
            return events
    return None


def _app_first_events(req: _StreamRequest, follow, ollama_running: bool) -> list[dict] | None:  # noqa: ANN001
    """What the app's own engine says before an act or a note search, when it
    answers this turn (no model, or From your notes): a study, plan or sum
    reader, a pasted link, an open-ended ask. None leaves the turn to the rest."""
    if req.images_raw or req.offer_act:
        return None  # the act a yes took up needs no reader of its words
    question = req.question or ""
    if (exact := _app_owned_events(req, follow, ollama_running)) is not None:
        return exact
    link = composer_web.url_in(question)
    if not _app_answers(req, ollama_running):
        return _unopened_link_events(req, link) or _model_on_events(req, question)
    if capability.bare_help(question):
        return [{"type": "answer", "delta": _capability_answer(req, ollama_running, _composer_voice())}]
    if not req.skill and (found := _general_events(req, follow, at_once=True) or chat_service_told.unlisted_events(req) or _held_or_open_events(req, follow)) is not None:
        return found
    return _asked_plainly(req, question, link, follow)


def _asked_plainly(req: _StreamRequest, question: str, link: str | None, follow) -> list[dict] | None:  # noqa: ANN001
    """After the notebook's own readers: a link, notes by their language, a general question, a thing told, an open-ended ask."""
    if link and composer_web.reads_link(question):
        return _link_events(req, link)
    #: "japanese note", "notes written in French" (INBOX 1490): notes found by
    #: their language, never a web search for the word.
    if (spoken := note_language.asked(question)) and not chat_bare_language.is_subject(req.session, question, spoken):
        return chat_extra.language_events(req.session, spoken, web_on=_web_pref_on())
    if not req.skill and (general := _general_events(req, follow)) is not None:
        return general
    if not req.skill and (told := chat_service_told.events(req, _composer_voice(), _reply_seed(req)[1])) is not None:
        return told
    if composer_suggest.open_ended(question):
        return _open_ended_events(req, question)
    return None


def _first_events(req: _StreamRequest, prepared: dict, ollama_running: bool, tools_only: bool) -> Iterator[dict]:
    """The turn's events before the agent is asked: an act, a starter the
    engine answers with no model, or the plain answer."""
    if _BULK_DELETE.match(" ".join((req.question or "").split())):
        #: A refusal in fixed words, model or none: the guard is the point.
        return iter([{"type": "answer", "delta": (
            "I will not delete everything in one go. Name one note instead, for example “delete the boiler note”: "
            "it waits for your Confirm, and Undo brings it back."
        )}])
    model = {"name": req.model_manager.chat_model(), "chosen": req.body.composer_only, "connected": req.body.composer_only and deps.get_ollama().is_running()}
    if (asked := setting_asks.events(req.question, deps.get_config(), ollama_running, **model)) is not None:
        req.drew.add("app")
        return iter(asked)  # a settings or capability question is the app's own (L-chat-797 to 799), never a note search
    own = prepared.get("early_events")
    #: "The difference between weather and climate" is already answered: only a turn with no answer of the app's own lacks a forecast.
    if (place := said_where.events(req.session, req.question or "") or (_no_forecast(req) if own is None else None)) is not None:
        return iter(place)
    if own is not None:
        #: The app's own reader wrote it (a plan, a countdown, a quiz): its
        #: times and counts are worked here, so no note is expected to hold them.
        prepared.update(app_first=True, read_by=next(iter(own), {}).pop("read_by", ""))
        return iter(own)
    if prepared["intent"] == intent.ACT:
        #: Kept the engine's with a model up, deliberately (decision 75's one
        #: exception): an act with no tools to hand (Chat's Ask mode, the Ask
        #: box) is done, not discussed, and its confirmation is the card's own
        #: line. With tools, `_plan_turn` gives the act to the agent instead.
        #: `_facts_turn` never takes an act, even one whose words also count,
        #: but a read said as one ("list my work notes", `_note_tool_read`).
        return _act_then_general(req, prepared, ollama_running)
    starter = _starter_read(req, ollama_running or tools_only)
    if starter:
        prepared.update(app_first=True, read_by=starter_acts.step(starter[0]))
        return _starter_events(req, starter)
    return _plain_events(req, prepared, ollama_running)


def _act_then_general(req: _StreamRequest, prepared: dict, ollama_running: bool) -> Iterator[dict]:
    """The act, then the general half of the same message ("remind me to buy eggs and tell me how to boil one")."""
    act, rest = chat_service_any.with_act(req.question or "", user_now(deps.get_config())) if _app_answers(req, ollama_running) else ("", "")
    yield from _act_events(replace(req, question=act) if rest else req, prepared)
    if rest:
        yield {"type": "answer", "delta": f"\n\n{rest}"}


def _starter_events(req: _StreamRequest, starter: tuple[str, dict]) -> Iterator[dict]:
    """The starter's answer line, then its act card (`ai/starter_acts.py`)."""
    kind, slots = starter
    yield from starter_acts.events(
        req.session, kind, slots, user_now(deps.get_config()), req.body.note_ids, req.history,
        document_ids=req.body.document_ids, board_ids=req.body.board_ids,
    )


def _spoken_act(req: _StreamRequest) -> str | None:
    """A spoken follow-on that is an act ("and delete it", "same for
    Tuesday", "pin the other one"), resolved over the chat's last five turns
    (`reading.follow`, decision 59 step 3): the sentence it stands for, or
    None so a question's follow-on stays `composer.follow_on`'s."""
    from tessellate.ai import reading

    now = user_now(deps.get_config())
    turns = [{"text": str(t.get("question") or ""), "objects": t.get("objects") or [], "done_act": t.get("done_act") or ""} for t in (req.history or [])[-reading.FOLLOW_TURNS:]]
    resolved = reading.follow(req.question, turns, now)
    if resolved is None or acts.parse(resolved[0], now) is None:
        return None
    return resolved[0]


def _exact_note_events(req: _StreamRequest, notes: list) -> list[dict]:
    """The engine's exact answer over the turn's notes, as events (an answer
    and its grounding), or the reminders' (`chat_extra.reminder_events`), or none
    (`composer_digest.exact`)."""
    current, _older = _current_notes(req, notes) if notes else (notes, [])
    result = composer_digest.exact(req.question or "", current, today=user_now(deps.get_config()).date()) if notes else None
    if not result:
        return chat_extra.facts_events(req.session, req.question or "", now=user_now(deps.get_config()).replace(tzinfo=None), chat=not req.body.notes_only, voice=_composer_voice(), persona=_persona(req)) or []
    return [{"type": "answer", "delta": result["text"]}, _composed_grounding_event(req, result)]


def _reads_rows(req: _StreamRequest, prepared: dict, by_model: bool) -> bool:
    """Whether the turn may be answered from a read tool's rows. An act is the act's own (`_first_events`), except a
    read said as one ("list my work notes") with a model up to say it: that is facts too. A lesson or a thing to make is
    not: "plan a three day trip to Rome" is not the days ahead."""
    if prepared["stats"] is not None or req.skill or chat_general.is_taught(req, by_model):
        return False
    return prepared["intent"] != intent.ACT or (by_model and not _asks_change(req.question or ""))


def _note_tool_read(req: _StreamRequest, prepared: dict, t: _Turn) -> None:
    """A read tool's answer (decision 59) is the whole notebook's, so the
    notes retrieval found are not its sources. Read with a model up too: a
    list is exact data, like a count, and the model is handed it as facts to
    say (`_fact_events`, decision 75) rather than reading the notes and
    miscounting (a 1.5B model said "two reminders" when there were three,
    2026-10-12). Not for a skill, whose steps read their own way."""
    by_model = t.ollama_running and not t.composed
    if _reads_rows(req, prepared, by_model):
        prepared["tool_read"] = _tool_read_events(req, prepared["notes"]) or _find_act_facts(req, prepared, _act_planned_events)
        if not prepared["tool_read"] and by_model and prepared["intent"] != intent.ACT:
            #: A figure or a tick the notes settle (a sum, a day, "did I"):
            #: the engine's own, handed to the model as facts too, so the
            #: answer is the same with a model on and off (second eye F6).
            prepared["tool_read"] = _exact_note_events(req, prepared["notes"])
        if prepared["tool_read"]:
            #: Not composed from them either: the Ask box's "Composed from
            #: your notes" label is for a quoted answer (INBOX 801).
            prepared["notes"] = []


def _own_window(req: _StreamRequest) -> bool:
    """"What did I do today" is its own question: not a follow-on to the answer before, and not that answer's note
    attached, which listed the note instead of the day's recap (L-chat-653)."""
    return activity.read(req.question or "", user_now(deps.get_config()).date()) is not None


def _charted(req: _StreamRequest):  # noqa: ANN202
    """The chart a question asks for, when the turn has no skill, picture or attached note to answer first."""
    if req.skill or req.images_raw or req.body.note_ids or req.body.document_ids:
        return None
    return composer_talk.chart_ask(req.session, req.body.question or "", req.history or [], user_now(deps.get_config()).date())


def _reads_follow_ons(req: _StreamRequest) -> bool:
    """Whether the composer reads this turn against the one before: it answers the turn, and no note was
    attached to it. An attached note is what "it" means, not the answer before (L-chat-960); one the
    frame already holds is the same subject."""
    attached = [i for i in req.body.note_ids or [] if i not in (chat_service_scope.last_frame(req).get("note_ids") or [])]
    if attached or (req.body.as_of and composer_dialogue.said_plainly(req.question)):  # as of a day, "what did I write" is that notebook
        return False
    return bool(req.body.notes_only and req.body.answer_from == "notes") or not req.ollama.is_running()


def _offer_taken(req: _StreamRequest) -> bool:
    """`take_up_offer`; then an act that names its note by id ("tag note 2 home", or "tag it home" bound to
    the one attached note) drops the attachment, which would make it a question about that note (L-chat-960)."""
    from tessellate.ai import frame_refs

    chat_service_walk.rewrite(req)
    taken = take_up_offer(req)
    if req.body.note_ids and frame_refs.names_note(req.question, user_now(deps.get_config())):
        req.body.note_ids = []
    return taken


def _order_them(req: _StreamRequest) -> str | None:
    """"Order them by words" read against the list the turn before asked for, or None."""
    from tessellate.ai import composer_extra  # its front door (tests/test_composer_boundary.py)

    turns = [t for t in req.history or [] if str(t.get("question") or "").strip()]
    return composer_extra.composer_follow_rank.order_them(req.question, str(turns[-1]["question"])) if turns and _reads_follow_ons(req) else None


def _cuts_last_reply(req: _StreamRequest, more) -> bool:  # noqa: ANN001
    """"Shorter" cuts the reply before (`composer_chat._shorter`); asked again "briefly" it came back as a different list, an agenda or the same reply (L-chat-750)."""
    return more is not None and more.kind == "length" and more.question.startswith("briefly, ") and bool(composer_chat.meta(req.question, req.history))


def _follow_up(req: _StreamRequest):
    """The follow-on the turn before gives this one: a spoken act stands in
    for the question itself; a composed turn's "tell me more" is
    `composer.follow_on`'s; None otherwise."""
    if acts_on_listed_task(req.question, req.history, user_now(deps.get_config())):
        return None  # "tick the first one" is the act on the task the list showed (R9-9), not a follow-on to rewrite
    req.question = chat_service_scope.named_act(req)
    composed = _reads_follow_ons(req)
    if composed and (meant := chat_general.example_ask(req.session, req.question, req.history)):
        req.question = req.body.question = meant  # "show me an example" searched the notes for "example" (L-chat-3654)
        return None
    more = composer.follow_on(req.question, req.history) if composed else None
    if _cuts_last_reply(req, more):
        return None
    #: "go on" after an offer takes the offer (L-chat-301), not more of the answer above it.
    if more is not None and more.kind == "more" and not composer_talk.offers.read(req.question, req.history):
        #: A composed "tell me more" is the turn before again at more length,
        #: not a search for the note it cited: since every answer's links
        #: name its objects (audit 1030 Z53), "more" after a summary was
        #: rewritten to "tell me more about the Lecture 5 note" and searched.
        return more
    if ordered := _order_them(req):
        req.question = req.body.question = ordered  # "order them by words" is "order my documents by words", asked as that (L-chat-708)
        return None
    if _offer_taken(req):
        return None
    spoken = _spoken_act(req) if req.history and not req.ollama.is_running() else None
    if spoken is not None:
        req.question = spoken
        return None
    return chat_service_scope.carried(req, composer.follow_on(req.question, req.history)) if composed else None


def _tools_provider(req: _StreamRequest, prepared: dict, ollama_running: bool):  # noqa: ANN202
    """Who answers a tool-using turn. INBOX 302 (the owner, 2026-09-24: needle
    "Yes, as an extra"): with no backend answering, a turn that may use tools
    can still run them through the needle extra when it is installed
    (`ai/tool_fallback.py` says why the order is what it is). Only the agent
    branch uses it: needle writes no prose, so a plain answer or a skill's
    written steps still need a model server, and `ollama_running` keeps
    saying the truth about that one. INBOX 801: and only for a turn the
    engine has no answer for (`_engine_answers`)."""
    if not ollama_running and req.use_tools and not req.skill and not _engine_answers(req, prepared):
        return tool_fallback.for_tools(req.ollama) or req.ollama
    return req.ollama
