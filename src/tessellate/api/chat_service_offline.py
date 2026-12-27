"""Split out of `chat_service.py` so that file stays under its size line: the replies that need no model: greetings, small talk, app answers, exact and fact events and the empty-notebook answers.

Moved whole, behaviour unchanged. Names tests patch on `chat_service` are
read back through `_cs()` at call time so the patch still takes effect.
"""
from __future__ import annotations

import copy
import sys
import logging
from collections.abc import Iterator
from datetime import timezone

from sqlalchemy.orm import Session

from tessellate.ai import (
    ask_focus, address, ask_sentence, fact_check, composer, composer_social, composer_unplaced, composer_aware,
    composer_digest_sentences, composer_suggest, find_it, personal, run_query,
)
from tessellate.ai import ask_chips, composer_empty, composer_smalltalk, composer_talk, persona_smalltalk, private_asks, question_noise, utilities
from tessellate.ai import (
    intent,
    librarian,
)
from tessellate.ai.answer_trim import trim_assistant_padding
from tessellate.api import chat_by_name, chat_extra, chat_general, chat_nearest, chat_people, chat_pinned, chat_ranking, chat_recent, chat_unsure, chat_service_walk
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.repo import notes as notes_repo
from tessellate.api.chat_request import ChatRequest, ChatResponse, _StreamRequest, _Turn, _composed, _in_full, _nothing_open
from tessellate.api.chat_pool import _or_empty_notebook
from tessellate.api.chat_web import _web_chip, _web_pref_on
from tessellate.api.chat_elsewhere import _related_elsewhere
from tessellate.api.chat_said import _capability_answer, _miss_events, _app_answers, _asks_capability, _asks_only_a_time, _tells_itself, _awareness, _engine_counts, _engine_stands, _held_reply, _help_events, _listed_below, _model_said, _newest_titles, _newest_word, _ping_offer, _related_sentence, _reply_seed, _saved_joke_reply, _sees, _stats_chart, _stats_listed, _suggest_events, reply_panel

from tessellate.api.chat_service_assist import _composer_embed, _composer_voice, _persona_voice, _tool_read_events


def _persona(req: _StreamRequest) -> tuple[str, ...]:
    """The chat persona's voices (`greeting_voice.Voice.names`): ("atlas",) when none, or personas off."""
    return tuple(_persona_voice(req).names)


def _speaker(req: _StreamRequest) -> str:
    """Who the capability rundown names: Atlas in the default voice (L-chat-862), no one under a persona (L-chat-769)."""
    return "Atlas" if _persona(req) == ("atlas",) else ""


def _cs():  # noqa: ANN202
    """`chat_service` read at call time, from `sys.modules` (it imports this module, so no import statement points back)."""
    return sys.modules["tessellate.api.chat_service"]



def _capability_response(body: ChatRequest, session: Session, prepared: dict, ollama_running: bool, seen: tuple) -> ChatResponse | None:
    question = body.question or ""
    if kept := private_asks.reply(session, question, body, composer_digest_sentences.about_this(question)):
        return ChatResponse(ai_response=kept, raw_results=[], search_mode="none", ollama_running=ollama_running)
    if prepared["intent"] != intent.ABOUT_APP:  # the only intent `_asks_capability` accepts: no request to build for the rest
        return None
    answer = _capability_answer(req, ollama_running, _composer_voice(), _speaker(req)) if _asks_capability(req := _cs()._stream_request(body, session, seen), prepared) else None
    return answer and ChatResponse(ai_response=answer, raw_results=[], search_mode=prepared["search_mode"], ollama_running=ollama_running)


def _welcome(req: _StreamRequest, seed: str, recent: list[str]) -> str:
    """The composed welcome for a hello (CHAT_PLAN 1353), or empty when the
    day's numbers cannot be read (the stored greetings answer then)."""
    try:
        return chat_extra.welcome_line(
            req.session, user_now(deps.get_config()).replace(tzinfo=None), question=req.question,
            voice=_cs()._chat_voice(req), seed=seed, said=recent, link=True,
        )
    except Exception:  # noqa: BLE001  # the stored greetings answer
        logging.getLogger("tessellate.chat").exception("chat: the composed welcome failed")
        return ""


def _persona_hello(req: _StreamRequest, welcome: str, ask: str, sees: str, recent: list[str], seed: str) -> str:
    """The persona says hello its own way; the day's facts after it are the
    composer's (the owner 2026-12-13). "" without a persona."""
    head = persona_smalltalk.welcome(_persona(req), user_now(deps.get_config()).hour, req.question or "", recent, seed)
    if not head or ". " not in welcome:
        return ""
    return "\n\n".join(p for p in (" ".join(p for p in (head, welcome.split(". ", 1)[1], ask) if p), sees) if p)


def _hello_reply(req: _StreamRequest, seed: str, recent: list[str]) -> str:
    """A hello answered with a welcome built from the day (CHAT_PLAN 1353), or
    "" when the day's numbers cannot be read."""
    if not (welcome := _welcome(req, seed, recent)):
        return ""
    sees = composer_aware.opening(_awareness(req), seed) if req.body.screen else ""
    #: The welcome already names the last note: no second sentence about it.
    invite = "" if "“" in welcome or "](#/notes/" in welcome else _newest_word(req.session)
    asks = composer_smalltalk.invitation(req.question, invite, _composer_voice(), seed) if invite else composer_smalltalk.greeting_ask(req.question, _composer_voice(), seed)
    how = composer_smalltalk.hello_how(req.question, _composer_voice(), [welcome, *recent], seed)
    if said := _persona_hello(req, welcome, how or asks, sees, recent, seed):
        return said
    welcome = address.greet(welcome, "" if _composer_voice() == "professional" else address.name_of(deps.get_config()), req.history, welcome=True)  # first hello only (G7); not in Neutral
    return "\n\n".join(p for p in (" ".join(p for p in (welcome, how or asks) if p), sees) if p)


def _joke_reply(req: _StreamRequest, seed: str) -> str:
    """A saved joke, else the app's own; a joke about a thing no note holds (small talk, never a search for the thing) owns up first."""
    joke = _saved_joke_reply(req, seed)
    about = composer_smalltalk.joke_subject(req.question)
    return f"I have no joke about {about}. {joke}" if joke and about and not joke.startswith("From your") else joke


def _own_reply(req: _StreamRequest, kind: str, last: dict, recent: list[str], seed: str) -> str:
    """A joke, or the persona's own thanks, "how are you" or goodbye line; "" otherwise."""
    if kind == "joke":
        return _joke_reply(req, seed)
    own = chat_extra.persona_talk(req.question or "", _persona(req), recent, seed) if kind in persona_smalltalk.KINDS else ""
    return composer_social.with_act_ran(own, kind, last) if own else ""


def _identity(req: _StreamRequest, recent: list[str], seed: str) -> str:
    """Who is talking, in the active persona's name (L-chat-800); "" for Atlas or another question."""
    from tessellate.ai import librarian, persona_identity

    config = deps.get_config()
    if config.get_preference("personas_off", False):
        return ""
    title = req.body.persona or str(config.get_preference("active_persona", "Atlas"))
    names = [str(p.get("name", "")) for p in [*config.get_preference("personas", []), *librarian.BUILTIN_PERSONAS]]
    return persona_identity.answer(req.question or "", title, list(dict.fromkeys(names)), recent, seed)


def _social_reply(req: _StreamRequest, prepared: dict) -> str:
    """The app's own reply to small talk (INBOX 741), never echoing the last
    three replies (the owner: "can it have more varied responses??")."""
    kind = composer_smalltalk.social_kind(req.question, prepared["intent"])
    recent, seed = _reply_seed(req, hourly=kind in ("greeting", "morning"))
    if who := _identity(req, recent, seed):
        return who
    last = (req.history or [{}])[-1] if req.history else {}
    #: A next step names only a subject whose notes were found: the turn
    #: before named notes (its `objects`), never "nothing matched" (INBOX 1459).
    asked = str(last.get("question") or "") if last.get("objects") else ""
    if kind in ("greeting", "morning") and (hello := _hello_reply(req, seed, recent)):
        return hello
    if composer_social.missed(req.question, kind, last):
        return _repair_reply(req, last, seed)
    if own := _own_reply(req, kind, last, recent, seed):
        return own
    said = composer_smalltalk.social(
        composer_social.heard(req.question, kind, last),
        prepared["intent"],
        str(last.get("answer") or ""),
        asked,
        voice=_cs()._chat_voice(req),
        recent=recent,
        seed=seed,
        invite=_newest_word(req.session),
        first_turn=not req.history,
        hour=user_now(deps.get_config()).hour,
    )
    #: Only a hello says what the app can see (composer awareness): after
    #: "lol" or a groan it was a line with nothing to say (INBOX 1459).
    if kind == "test" and (subject := composer_social.ping_subject(req.question)):
        said = composer_social.ping(said, chat_extra.mentioning(req.session, subject), subject, _composer_voice(), seed)
    said = composer_social.with_act_ran(said, kind, last)
    sees = _sees(req, kind, seed)
    return f"{said}\n\n{sees}" if sees else said


def _repair_reply(req: _StreamRequest, last: dict, seed: str) -> str:
    """"Not what I asked" (INBOX 1485): the miss owned, what the ask before was
    read as, and its better reading (Atlas on itself). Never a search."""
    last = composer_social.repaired_turn(req.history or [], last)
    asked = str(last.get("question") or "")
    better = personal.about_me(asked) or ""
    if not better and question_noise.social_kind(asked) == "who":
        better = composer_smalltalk.social(asked, intent.SMALLTALK, voice=_cs()._chat_voice(req), seed=seed)
    return composer_social.repair(asked, last, better, _composer_voice(), seed)


def _call_events(req: _StreamRequest) -> list[dict]:
    """A message that only called the assistant: here, and three things to
    ask next as chips (an "ask" offer; the follow-on strip draws them)."""
    recent, seed = _reply_seed(req)
    line = composer_smalltalk.call(req.address.names, recent=recent, seed=seed, voice=_composer_voice())
    asks = composer_smalltalk.call_asks(seed)
    #: One bare word with no greeting may be a word the person meant to look up
    #: and no note holds yet (or only a private one): the first chip searches it
    #: (notes audit 2026-12-06, L-chat-316). "yo bro" stays a plain call.
    names = req.address.names
    if not req.address.greeting and len(names) == 1 and names[0].isalpha():
        asks = [f"What do I know about {names[0]}?", *asks[:2]]
    return [
        {"type": "answer", "delta": line},
        {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}},
    ]


def _itself_events(req: _StreamRequest) -> list[dict] | None:
    """Who the persona is, or its own small talk (L-chat-800)."""
    if who := _identity(req, *_reply_seed(req)):
        return [{"type": "answer", "delta": who}]
    return chat_extra.talk_events(req.session, req.body.question or "", req.history or [], _reply_seed(req)[1], req.question or "", _composer_voice(), _persona(req)) or None


def _app_said(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list[dict] | None:
    """What the app says itself when it answers (`_app_answers`): about Atlas
    ("do you have feelings", the owner, 2026-10-11), a capability, a call, a
    place ("where is the bin?", `ai/find_it.py`, with a link that opens it),
    or that nothing is open."""
    if itself := _itself_events(req):
        return itself
    if _asks_capability(req, prepared):
        #: The question the rundown suggests is a chip beside its follow-ons, with or without a model (L-chat-468).
        said = [{"type": "answer", "delta": _capability_answer(req, ollama_running, _composer_voice(), _speaker(req))}]
        return composer_talk.Closing(req.session, req.body.question or "", user_now(deps.get_config()).date(), history=req.history, lift=ask_chips.lift, own=lambda: chat_recent.own_asks(req.session), own_first=True).apply(said)
    if req.address is not None and req.address.call:
        return _call_events(req)
    #: "Where did I run" asks the runs' places (L-chat-629), not where Run a skill is in the app.
    placed = find_it.answer(req.question or "") if not req.images_raw and not run_query.asks_runs(req.question or "") else None
    #: "Where is my internship" with a note titled Internship asks the note, not the app's web search (L-chat-1906).
    if placed is not None and ask_sentence.said(req.session, req.question or "", user_now(deps.get_config()).replace(tzinfo=None), composer._words) is not None:  # noqa: SLF001
        placed = None
    if placed is not None:
        return [{"type": "answer", "delta": placed["text"], "from": "app"}, {"type": "offer", "offer": placed["offer"]}]
    if _nothing_open(req.body):
        return [{"type": "answer", "delta": composer_digest_sentences.PHRASES["nothing_open"]}]
    return None


def _stats_events(stats: dict, question: str = "") -> list[dict]:
    """A counted answer, its chart, its panel, and its one acting offer
    (decision 70), drawn as a link on its line."""
    out = [{"type": "answer", "delta": stats["text"] + _listed_below(stats)}]
    #: Cards carry a ranked count; the bar chart is for a count with no share to draw.
    cards = chat_ranking.stats_ranking(stats)
    drawn = None if cards else _stats_chart(stats)
    if cards is not None:
        out.append(cards)
    if drawn is not None:
        out.append({"type": "chart", "chart": drawn})
    panel = reply_panel(str(stats.get("kind") or ""), question)
    if panel is not None:
        out.append(panel)
    if stats.get("offer"):
        out.append({"type": "offer", "offer": stats["offer"]})
    return out


def _exact_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list[dict] | None:
    """**A counted answer, streamed as one piece**, or a read tool's answer
    with no model. See the same branch in `chat()`: the number is already
    exact and already a sentence, so there is nothing to generate and nothing
    to wait for. It arrives before a local model would have finished loading,
    and it arrives at all when no model is running. None when the stream
    goes on to compose or generate."""
    if figured := chat_extra.figures_events(req.session, req.body.question or "", req.history or [], user_now(deps.get_config()).date(), (req.body.open_note_id, *req.body.note_ids)):
        return figured  # F6: a sum or a comparison over what the last answer showed, with a model up or not
    said = _app_said(req, prepared, ollama_running) if _app_answers(req, ollama_running) or _tells_itself(req, prepared) else None
    if said is not None:
        return said
    if prepared["stats"] is not None:
        return _stats_events(prepared["stats"], req.question or "")
    if not ollama_running or prepared.get("tool_read"):
        shown = prepared["tool_read"] if "tool_read" in prepared else _tool_read_events(req, prepared["notes"])
        if shown:
            return list(shown)
    return None


def _listed(prepared: dict, answers: list[dict]) -> list[dict]:
    """The list the engine drew under its answer, or the figures' own."""
    drawn = [{"type": "answer", "delta": e["delta"]} for e in answers if e.get("attached")]
    return drawn or (_stats_listed(prepared["stats"]) if prepared["stats"] is not None else [])


def _fact_events(req: _StreamRequest, prepared: dict, t: _Turn) -> Iterator[dict]:
    """**The engine's facts, the model's words** (CHAT_PLAN decision 75; the
    owner, 2026-10-27: "I want the ai to be able to do what the composer can
    do but better"). The engine's exact answer (`_exact_events`: a count, a
    worked sum, the app's records, a read tool's rows) goes to the model as
    facts (`librarian.build_facts_messages`); the model writes the reply, and
    the engine's own parts ride under it unchanged: the list it drew (the
    `attached` answer), its chart, its panel, its offer.

    The reply is held until it is checked, never streamed then withdrawn: a
    reply of one or two sentences, against a figure the person may act on.
    Prose that states a figure the facts lack, or a count without its figure,
    or a model that fails, leaves the engine's own answer, with no model named
    under it (a second `meta`, which every client reads as the latest)."""
    engine = list(_exact_events(req, prepared, True) or [])
    answers = [e for e in engine if e.get("type") == "answer"]
    listed = _listed(prepared, answers)
    facts = "".join(str(e.get("delta") or "") for e in answers)
    counts = _engine_counts(prepared, answers)
    #: A reading of the notes goes as a draft with them (L-chat-495, `chat_unsure`).
    notes = chat_unsure.notes_for(req.session, prepared, facts)
    messages = librarian.build_facts_messages(
        _in_full(req), facts, style=prepared["style"], profile=prepared["profile"], history=req.history,
        persona_prompt=req.persona_prompt, mode=req.mode, notes=notes, worked=(worked := not notes and utilities.kind_of(req.question or "") is not None),
    )
    held = _held_reply(req, messages)
    prose = trim_assistant_padding(held["prose"]).strip()
    needs_figure = chat_unsure.needs_figure(prepared, bool(listed), bool(notes), req.question or "")
    #: A sum worked out here is not something the notes said.
    if facts and not (worked and fact_check.credits_notes(prose, req.question or "")) and fact_check.keeps(prose, facts, req.question or "", counts, needs_figure, user_now(deps.get_config())):
        yield from held["thinking"]
        yield from _model_said(prose, listed, engine, held["stats"])
        return
    yield from _engine_stands(req, prepared, t, engine, held)


def _no_notes_line(req: _StreamRequest, ollama_running: bool) -> str:
    """A subject-less question about a time with no note in it ("what did I
    write last month"), said as that with where the notes are; for any
    other question, or when a model answers, the plain "nothing matched" (O1)."""
    if ollama_running and not _composed(req, ollama_running):
        return librarian.NO_RESULTS_MESSAGE
    planned = composer.plan(req.question or "")
    #: Only a recall ("what did I write in May") says nothing was written; "how
    #: much did I save in May" asks about what the notes hold (audit 1031 C3).
    if not planned.window or planned.terms or not planned.window_phrase or planned.kind != "recall":
        return librarian.NO_RESULTS_MESSAGE

    from tessellate.ai.tools._common import _visible

    first, last = notes_repo.created_span(req.session, _visible())
    #: Both windows of "last week or the week before" (L-chat-371), never the first alone.
    when = " or ".join(w[2] for w in planned.windows) or planned.window_phrase
    said = composer_empty.empty_window(
        when,
        first.date() if first else None,
        last.date() if last else None,
        voice=_composer_voice(),
        seed=req.question or "",
        register=_cs()._chat_voice(req),
        window=planned.window,
    )
    return _with_besides(req, planned.window, when, said)


def _with_besides(req: _StreamRequest, window: tuple, when: str, said: str) -> str:
    """No notes is not nothing: a document made that day is said beside it (the owner, 2026-12-13)."""
    from tessellate.ai import activity

    now = user_now(deps.get_config())
    if window[0] > now.date():
        return said
    besides = activity.besides_notes(req.session, window, composer.window_said(when, window), now.tzinfo or timezone.utc)
    return f"{said}\n\n{besides}" if besides else said


def _with_older(text: str, older: list, result: dict) -> str:
    """The answer, and one line on what an older note said, when the answer
    came from the notes and one was set aside (never silently dropped)."""
    from tessellate.ai import supersede

    if not older or not result.get("grounding"):
        return text
    line = supersede.older_line(older, voice=_composer_voice(), today=user_now(deps.get_config()).date(), seed=len(text))
    #: "It's your only note on that so far" is not true with an older one.
    kept = [part for part in text.split("\n\n") if not composer_digest_sentences.is_only_claim(part)]
    return "\n\n".join([*kept, line])


def _changed_line(req: _StreamRequest, text: str, current: list, result: dict) -> str:
    """"Has the launch date changed": the answer is whether two notes disagree on the day, ahead of the notes themselves."""
    from tessellate.ai import supersede

    said = supersede.changed(req.question or "", current, user_now(deps.get_config()).date()) if result.get("grounding") else ""
    return said or text


def _with_lapsed(text: str, current: list, result: dict, req: _StreamRequest) -> str:
    """The answer, and one line when the note it came from says how long it
    holds and that has passed (O11, `supersede.lapsed`)."""
    from tessellate.ai import supersede

    if not current or not result.get("grounding"):
        return text
    today = user_now(deps.get_config()).date()
    found = supersede.lapsed(req.question or "", current, today)
    if found is None:
        return text
    return text + "\n\n" + supersede.lapsed_line(found, voice=_composer_voice(), today=today, seed=len(text))


def _bare_small_talk(req: _StreamRequest, prepared: dict) -> bool:
    """A short hello, thanks or goodbye and nothing else: the one small talk the app answers well alone."""
    asked = (req.question or "").strip()
    if question_noise.catching_up(asked):
        return False  # "hey what's been happening?" opens with a hello but asks for the recap: the model is handed it
    return len(asked.split()) <= 4 and composer_smalltalk.social_kind(asked, prepared["intent"]) in ("greeting", "morning", "thanks", "bye")


def _bare_small_talk_events(req: _StreamRequest, prepared: dict) -> list[dict] | None:
    """A bare hello, thanks or goodbye costs no model round (L-chat-791): the app's own line, instant, in the persona's voice."""
    if req.body.notes_only or not _bare_small_talk(req, prepared):
        return None  # the Ask box's hello is `_small_talk_events`' hint or composed line, not a chat reply
    #: A tapped hello ("heyy") or a persona's aside is the same line the no-model chat says (decision 75).
    recent, seed = _reply_seed(req)
    if (own := chat_extra._hello_or_aside(req.body.question or "", _composer_voice(), recent, seed, req.history or [], _persona(req))) is not None:
        return [*own, *_hello_pick_up(req, prepared)]
    #: The pick-up offer too (L-chat-1671): a hello with a note open offers it with a model up as it does without one.
    return [{"type": "answer", "delta": _social_reply(req, prepared)}, *_ping_offer(req, prepared), *_persona_asks(req, prepared), *_hello_pick_up(req, prepared)]


def _small_talk_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list | None:
    """The events for small talk the app answers itself, or None when a model
    should (the caller builds its messages)."""
    helped = _help_events(req, prepared, ollama_running)
    if helped is not None:
        return helped
    if _composed(req, ollama_running) and prepared["intent"] == intent.GENERAL:
        return [{"type": "answer", "delta": librarian.NOTES_ONLY_CHOSEN}, *chat_general.offer(req)]
    if _composed(req, ollama_running):
        #: The app answers small talk itself when the answer is composed (the
        #: Ask box's From your notes, or no model): "what can you do" or
        #: "hello" there used to get no answer at all (engine probe P2).
        return [{"type": "answer", "delta": _social_reply(req, prepared)}, *_ping_offer(req, prepared), *_persona_asks(req, prepared), *chat_service_walk.greeting_events(req)]
    #: A question about one thing Atlas can do is not small talk: with a model
    #: up it goes to the model with the app's own line (decision 75).
    if req.body.notes_only and prepared["intent"] != intent.GENERAL and not _asks_capability(req, prepared):
        # The Notes tab's Ask box has one job (§35A). A greeting is the one
        # input it has nothing to do with, so it says what it is for rather
        # than spending a model round chatting back.
        #
        # Its own event type, not an "answer". Reported after the first
        # version shipped: a paragraph of instructions sitting where the
        # answer goes, beside a results panel reading "No matching
        # records", reads as the app having failed. As a hint the client
        # can render it as what it is, a prompt with questions you can
        # click: and can leave the empty results panel out, since nothing
        # was searched for.
        return [{"type": "hint", "text": librarian.ASK_IS_FOR_NOTES, "examples": librarian.ASK_EXAMPLES}]
    if not ollama_running:
        #: The app's own voice, warm and varied (INBOX 741): with no model
        #: running Chat still answers from the notes, so small talk says
        #: so rather than "the AI model isn't running".
        return [{"type": "answer", "delta": _social_reply(req, prepared)}, *_ping_offer(req, prepared), *_persona_asks(req, prepared), *chat_service_walk.greeting_events(req)]
    return None


def _hello_pick_up(req: _StreamRequest, prepared: dict) -> list[dict]:
    """The pick-up offer on a hello or a good morning only, never on thanks or goodbye."""
    return chat_service_walk.greeting_events(req) if composer_smalltalk.social_kind(req.question or "", prepared["intent"]) in ("greeting", "morning") else []


def _persona_asks(req: _StreamRequest, prepared: dict) -> list[dict]:
    """A persona's hello offers its starter asks as the next chips (the owner 2026-12-13)."""
    if composer_smalltalk.social_kind(req.question or "", prepared["intent"]) not in ("greeting", "morning"):
        return []
    asks = persona_smalltalk.asks(_persona(req), _reply_seed(req)[1])
    return [{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}}] if asks else []


def _conversational_messages(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list:
    #: Small talk reaches the model as it was said, its nickname and all
    #: ("thanks legend"): the name came off only so nothing searched it.
    said = question_noise.tidy(req.body.question) if req.address is not None else req.question
    return librarian.build_conversational_messages(
        f"{said}\n\n{req.image_context}" if req.image_context else said,
        prepared["intent"],
        style=prepared["style"],
        profile=prepared["profile"],
        history=req.history,
        persona_prompt=req.persona_prompt,
        mode=req.mode,
        images=req.images,
        pinned=chat_pinned.notes_for_prompt(req.session),
        #: Decision 75: the capability line reaches the model as a fact.
        context="\n".join(
            part
            for part in (
                _capability_answer(req, ollama_running, _composer_voice(), _speaker(req)) if _asks_capability(req, prepared) else "",
                composer_aware.model_context(_awareness(req)) if req.body.screen else "", chat_extra.remark_facts(req.session, req.question or ""),  # remark parity, INBOX 1749
                persona_smalltalk.MODEL_LINE if req.persona_prompt and composer_smalltalk.social_kind(req.question or "") in persona_smalltalk.KINDS else "",  # persona small talk parity (the owner 2026-12-13)
            )
            if part
        ),
    )


def _personal_unsearched(req: _StreamRequest, ollama_running: bool) -> str:
    """What the notebook says of its writer ("what have I been studying
    lately"), read from every note, when the search found none: "lately"
    narrowed the search to recent notes, and the note that says it was
    older (audit 1030 Z59). Only where the app answers itself."""
    if ollama_running and not _composed(req, ollama_running):
        return ""
    own = personal.answer(req.question, lambda: personal.notes_of(req.session), user_now(deps.get_config()).date())
    return str(own["text"]) if own else ""


def _unplaced_events(req: _StreamRequest) -> list[dict]:
    """A message nothing placed, with no note to answer it (INBOX 1490): a
    short question back, with the notes and the web as its two chips, never a
    web search the person did not ask for."""
    if (by_name := chat_by_name.events(req, None, composer._words, composer_unplaced.unplaced)) is not None:
        return by_name
    req.drew.add("asked_back")
    if unsaid := ask_focus.unsaid(req.session, req.question or "", req.history, user_now(deps.get_config())):
        return [{"type": "answer", "delta": unsaid}]
    web_on = _web_pref_on()
    said = composer_unplaced.clarify(req.question or "", web_on=web_on, voice=_composer_voice(), seed=_reply_seed(req)[1])
    asks = composer_unplaced.chips(req.question or "", web_on=web_on, previous=composer_talk.stumped_asks(req.session, req.history, user_now(deps.get_config()).date()))
    return [{"type": "answer", "delta": said}, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}}]


def _of_the_day_meant(req: _StreamRequest) -> _StreamRequest:
    """The turn with "how about the day before that?" put as the question it stands for: an empty day is said as one."""
    follow = composer.follow_on(req.question or "", req.history) if req.history else None
    if follow is None or follow.kind != "window" or not follow.question:
        return req
    meant = copy.copy(req)
    meant.question = follow.question
    return meant


def _no_notes_events(req: _StreamRequest, ollama_running: bool, prepared: dict) -> list:
    req = _of_the_day_meant(req)
    # An attached image and "no matching notes" are unrelated: retrieval never
    # sees the image, so an empty search result must not stand in for "there's
    # nothing to look at" (same fix as `librarian.answer`'s own guard).
    unknown = None if req.images_raw else composer_suggest.unknown_action(
        req.question or "", _newest_titles(req.session), embed=_composer_embed(), seed=_reply_seed(req)[1])
    if unknown is not None and not ollama_running:
        #: An instruction nothing understood is not a search for its words.
        return _suggest_events(unknown)
    own = _personal_unsearched(req, ollama_running)
    if own:
        return [{"type": "answer", "delta": own}]
    if not (ollama_running and not _composed(req, ollama_running)) and (nearest := chat_nearest.outside_the_window(req, composer.plan(req.question or ""), composer._words)) is not None:
        return nearest
    if not ollama_running and not req.images_raw and composer_unplaced.unplaced(req.question or ""):
        return _unplaced_events(req)
    return _no_notes_answer(req, ollama_running, prepared) + (chat_general.offer(req) or _web_chip(req))


def _no_notes_answer(req: _StreamRequest, ollama_running: bool, prepared: dict) -> list:
    """The line for a question no note answers, and what else the notebook holds on it."""
    events: list = _miss_events(req, ollama_running, prepared, _or_empty_notebook(req.session, _no_notes_line(req, ollama_running)))
    #: A day with nothing in it graphs where the notes run (INBOX 1333 b).
    if _asks_only_a_time(req.question) and not (ollama_running and not _composed(req, ollama_running)):
        from tessellate.ai import slash_more

        strip = slash_more.empty_timeline(req.session, user_now(deps.get_config()).date())
        if strip is not None:
            events.append(strip)
    # …but the notebook is more than its notes. See `_related_elsewhere`: a
    # question answered by a document, a saved chat or a reminder used to end
    # here regardless.
    #: Not for a question that is only a day ("what did I write today"): the
    #: items it would name matched the words "write" and "today", and "it" had
    #: no referent (audit 1029 C12).
    related = [] if _asks_only_a_time(req.question) else _related_elsewhere(req.session, req.question, req.body.chat_id)
    if related:
        events.append({"type": "answer", "delta": _related_sentence(related)})
        events.append({"type": "related", "items": related})
    return events


def _early_small_events(req: _StreamRequest, prepared: dict, ollama_running: bool) -> list[dict] | None:
    """The person's name, or a bare hello or thanks: no model round (G7, L-chat-791)."""
    if (named := chat_extra.name_events(req.session, req.question or "") or chat_people.nickname_events(req.session, req.question or "")) is not None:
        return named
    return _bare_small_talk_events(req, prepared) if ollama_running else None
