"""Dashboard insights: stats, on-this-day, weekly digest."""

from __future__ import annotations

import json
import math
import random
import re
from collections.abc import Iterator
from contextlib import nullcontext
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import (
    adapt_feeds,
    address,
    backend_hint,
    composer_compose,
    greeting_compose,
    greeting_fact,
    greeting_reply,
    greeting_voice,
    librarian,
    presets,
)
from tessellate.ai.answer_trim import trim_assistant_padding
from tessellate.ai.greeting_names import (  # noqa: F401  (re-exported: tests import the guards from here)
    _greets_a_stranger,
    _name_mentions,
    _repair_misspelt_name,
)
from tessellate.ai.ollama_client import OllamaError
from tessellate.api import chat_turn, paging
from tessellate.api.chat_agent import stop_when_gone
from tessellate.core import activity, clock, companion_events, deps, deadline, first_line, jobs, model_gate
from tessellate.core.config import days_from_today, user_now
from tessellate.core.database import Entry, utcnow
from tessellate.core.deps import get_session
from tessellate.entry import manager, paths
from tessellate.repo import categories as categories_repo
from tessellate.repo import insights as insights_repo
from tessellate.repo import tags as tags_repo

router = APIRouter(prefix="/insights", tags=["insights"])

ACTIVITY_DAYS = 14  # the dashboard's little activity strip
HEATMAP_DAYS = 371  # 53 whole weeks, the contribution-style heatmap


@router.get("/stats")
def stats(session: Session = Depends(get_session)) -> dict:
    # Drafts and boards are not counted: the Notes list and its sidebar leave
    # both out (a board is an Entry row, MINDMAP_PLAN §2), and the owner asked
    # "do I have 29, 30 or 31 notes?" when this said one number and the list
    # another. Measured again after boards: dashboard 75, list 40.
    #: The count and the oldest day in one statement (same filter): Ask's as-of
    #: slider spans from the oldest note (L-world-class-352), inside the route's
    #: statement budget (tests/test_perf_budget.py).
    total, oldest = insights_repo.total_and_oldest(session)
    by_category = categories_repo.note_counts(
        session, Entry.is_deleted == False, Entry.is_draft == False, Entry.is_board == False  # noqa: E712
    )

    # Entries per day for the activity strip, oldest day first.
    start = utcnow() - timedelta(days=ACTIVITY_DAYS - 1)
    #: The day is all this reads, so it asks for the day: loading each note
    #: whole (its text and every other column, as an object) was 204 ms on
    #: 5,000 recent notes and is nothing as a bare column.
    recent = insights_repo.created_since(session, start.replace(hour=0, minute=0, second=0))
    per_day = [0] * ACTIVITY_DAYS
    today = utcnow().date()
    for created_at in recent:
        offset = (today - created_at.date()).days
        if 0 <= offset < ACTIVITY_DAYS:
            per_day[ACTIVITY_DAYS - 1 - offset] += 1

    return {
        "total_entries": total or 0,
        "oldest_day": oldest.date().isoformat() if oldest else None,
        "categories": [{"name": name, "count": count} for name, count in by_category],
        "per_day": per_day,
        "days": ACTIVITY_DAYS,
        #: The review queue's size (WORLD_CLASS_PLAN section 17, row 1), for
        #: the Categories widget's line; the queue itself is the Notes filter
        #: `is:review`.
        "to_review": manager.review_queue_count(session),
    }


# Time-of-day greeting phrases used when the local model isn't available.
# Deliberately name-free: the frontend appends the user's preferred name.
GREETING_FALLBACKS = {
    "morning": ["Good morning", "Welcome to a fresh morning", "It is time to start the day"],
    "afternoon": ["Good afternoon", "I hope today is going well", "It is time for an afternoon check-in"],
    "evening": ["Good evening", "The day is winding down", "It is time for an evening check-in"],
    "night": ["You are up late", "It is a quiet hour for writing", "The night is yours"],
}

# Keep the greeting from settling into one rut: each generation is nudged
# toward a different flavour, so the banner feels like it's paying attention
# rather than replaying the same line.
GREETING_FLAVOURS = (
    "a plain warm hello",
    "a light remark about the time of day",
    "a gentle nudge to capture a thought",
    "a short welcome back",
    "an encouraging line about their notes",
    "a relaxed, casual aside",
)

GREETING_PROMPT = (
    "Write ONE short greeting for someone opening their personal notebook app. "
    "It is currently {block}. Make it {flavour}. Rules: 2 to 13 words, no name, "
    "no quotation marks, no emoji, and do not mention the app by name. Not a "
    "question, and no pet names. End it with a full stop. Reply with the "
    "greeting only."
)

# When the user has set a display name we usually ask the model to weave it in,
# so the greeting reads naturally ("Morning, Sam.") instead of always being a
# phrase with a name bolted on. The name comes from preferences, never
# hardcoded. Not every greeting uses it, so it doesn't get repetitive.
GREETING_PROMPT_NAMED = (
    "Write ONE short greeting for {name}, who is opening their personal "
    "notebook app. It is currently {block}. Make it {flavour}. Rules: 2 to 13 "
    "words, use the name {name} exactly once and spell it exactly as given, no "
    "quotation marks, no emoji, and do not mention the app by name. Not a "
    "question, and no pet names. End it with a full stop. Reply with the "
    "greeting only."
)

# How often a greeting addresses the user by name when one is set.
NAME_USE_CHANCE = 0.75

# The greeting is stored without its final mark so the display name can be
# appended cleanly ("Good morning" + ", Sam" + "."). The mark travels
# separately in `punctuation`. An exclamation mark comes back as a full stop:
# the app's copy carries none (CLAUDE.md, standing order 6), and a small model
# reaches for one whether or not it is asked to (INBOX 472).
_TERMINAL_MARKS = ".!?"


def _clean_greeting(raw: str) -> tuple[str, str] | None:
    """Return (phrase, terminal mark): or None if the reply is unusable."""
    text = first_line.of(raw)
    text = text.strip().strip("\"'`*").strip()
    mark = "."
    # Remember a question so the greeting keeps its tone, then strip trailing
    # punctuation so a name can be appended after it.
    while text and text[-1] in _TERMINAL_MARKS + ",;:":
        if text[-1] == "?":
            mark = "?"
        text = text[:-1].rstrip()
    # A little headroom over the prompt's word limit, since a woven-in name
    # costs a word or two.
    #: One word is a reply, not a greeting ("Ok." from a model that answered
    #: "ok", audit 1031 SH9); the banner needs a phrase.
    if not text or len(text) > 56 or not 2 <= len(text.split()) <= 9:
        return None
    # Small local models often answer in lowercase; the banner is a sentence,
    # so open it with a capital. Only the first character is touched, leaving
    # any legitimately capitalised words alone.
    return _sentence_case(text), mark


def _sentence_case(text: str) -> str:
    return text[0].upper() + text[1:] if text else text


def _greeting_voice(config) -> greeting_voice.Voice:  # noqa: ANN001
    """The voice of the persona the banner speaks as: read from its prompt text, not its name."""
    asked = str(config.get_preference("dashboard_persona", "") or "").strip() or None
    return greeting_voice.voice_of(librarian.resolve_persona_prompt(asked, config), asked or str(config.get_preference("active_persona", "Atlas")))


def _composed_greeting(session, config, block: str, rotate: int = 0) -> tuple[str, str, str, bool, bool, dict | None]:  # noqa: ANN001
    """(phrase, mark, source, names_you, persona, fact): a plain hello in the persona's voice (INBOX 876,
    L-chat-291) and the notebook's one true fact, if any (L-chat-954); `rotate` is the Regenerate step."""
    try:
        now = user_now(config)
        voice = _greeting_voice(config)
        facts = greeting_compose.gather(session, now)
        found = greeting_fact.pick(session, now, facts)
        phrase, mark = greeting_voice.compose(now, facts, voice, rotate, due=found is not None and found.kind in ("overdue", "due_today"))
        return phrase, mark, "composed", voice.names_you, "atlas" not in voice.names, ({"kind": found.kind, "text": found.text, "said": found.said, "at": found.at} if found else None)
    except Exception:  # noqa: BLE001  # the banner never fails over a count
        return random.choice(GREETING_FALLBACKS.get(block) or GREETING_FALLBACKS["morning"]), ".", "fallback", False, False, None


def _personal(config) -> bool:  # noqa: ANN001
    """The person's "Lines written from your notes" switch (L-chat-17)."""
    return config.get_preference("personal_wording", True) is not False


@router.get("/greeting")
def greeting(block: str = "morning", rotate: int = Query(0, ge=0, le=100_000), session: Session = Depends(get_session)) -> dict:
    """A short greeting phrase for the dashboard banner.

    AI-written when the local model is up, otherwise a handwritten fallback, 
    the banner must never depend on Ollama being available. The phrase never
    contains a name; the frontend adds one from preferences.
    """
    config = deps.get_config()
    if not _personal(config):
        #: Off: a plain hello, from no note and no model.
        phrase = random.choice(GREETING_FALLBACKS.get(block) or GREETING_FALLBACKS["morning"])
        return {"greeting": phrase, "punctuation": ".", "append_name": address.dashboard_append(address.name_of(config), ".", user_now(config).date(), block), "source": "plain"}
    phrase, mark, source, names_you, persona, fact = _composed_greeting(session, config, block, rotate)
    fallback = {
        "greeting": phrase,
        "punctuation": mark,
        #: Composed phrases are name-free; the server decides which take the
        #: name (`ai/address.py`: the first of the day, about one in three, never a question).
        "append_name": address.dashboard_append(address.name_of(config), mark, user_now(config).date(), block, phrase, persona) or (names_you and mark != "?" and address.name_fits(phrase)),
        "source": source,
        "fact": fact,
    }

    ollama = deps.get_ollama()
    body = fallback if not backend_hint.running(ollama) else _greeting_within(config, ollama, block, fallback, pressed=rotate > 0)
    return _one_address(body, address.name_of(config))


def _one_address(body: dict, name: str) -> dict:
    """The banner calls the person one way at most, composed or the model's
    (decision 75): "Nice to see you, traveller." or "Nice to see you, Brayden.",
    never both (the owner, 2026-12-13)."""
    phrase, append = address.one_address(body["greeting"], name, bool(body.get("append_name")))
    return {**body, "greeting": phrase, "append_name": append}


#: How long the banner waits for the model's greeting before it shows the
#: composed one (audit 1030 A39: a hung model held the route 4,005 ms).
GREETING_WAIT = 0.5
_GREETING_FLIGHT: dict[str, Future] = {}


def _greeting_within(config, ollama, block: str, fallback: dict, pressed: bool = False) -> dict:  # noqa: ANN001
    """The model's greeting if it comes within `GREETING_WAIT`, else the
    composed one now. A call that runs late is not cancelled: the next
    request takes its result, and while one is still running no second is
    started, so a hung model costs one thread and no wait."""
    #: A late line asked in another voice is not this one's: drop it.
    speaks = (config.get_preference("dashboard_persona", ""), config.get_preference("active_persona", "Atlas"))
    soon = fallback if pressed else {**fallback, "later": math.ceil(model_gate.RETRY_SECONDS)}
    flight = _GREETING_FLIGHT.get(block)
    if flight is not None and getattr(flight, "speaks", speaks) != speaks:
        del _GREETING_FLIGHT[block]
        flight = None
    if flight is not None:
        if not flight.done():
            return soon
        _GREETING_FLIGHT.pop(block, None)
        try:
            return flight.result()
        except Exception:  # noqa: BLE001  # a failed late call is the composed greeting
            return fallback
    #: A press never waits for the window, and is not told to ask again: the
    #: re-ask would replace the line the person chose.
    wait = 0 if pressed else model_gate.quiet_in()
    if wait:
        return {**fallback, "later": math.ceil(wait)}
    flight = jobs.future("greeting", _ai_greeting, config, ollama, block, fallback, pressed)
    flight.speaks = speaks
    _GREETING_FLIGHT[block] = flight
    try:
        result = flight.result(timeout=GREETING_WAIT)
    except FutureTimeout:
        return soon
    except Exception:  # noqa: BLE001  # any model failure degrades to the composed greeting
        result = fallback
    _GREETING_FLIGHT.pop(block, None)
    return result


def _true_fact(fallback: dict, names=()) -> str:  # noqa: ANN001
    """The notebook's one true fact (`greeting_fact`) and the persona's voice sheet:
    the model is handed what to say and how (L-chat-955; parity, decision 75)."""
    fact = fallback.get("fact") or {}
    return greeting_reply.brief(str(fact.get("text", "")), names)


def _greeting_prompts(config, block: str, name: str, use_name: bool, fallback: dict, voice_names=()) -> tuple[str, str]:  # noqa: ANN001
    """The system prompt (flavour, composed fact, persona) and the user line for one greeting."""
    flavour = random.choice(GREETING_FLAVOURS)
    # dashboard_persona is an independent override (asked for directly: the
    # dashboard greeting shouldn't have to match whichever persona is active
    # for Chat/search). Empty/unset falls through to that same active
    # persona: resolve_persona_prompt's own `name or active_persona`
    # default: so nothing changes for anyone who hasn't set one.
    dashboard_persona_name = str(config.get_preference("dashboard_persona", "") or "").strip() or None
    persona = librarian.resolve_persona_prompt(dashboard_persona_name, config)
    system = (
        GREETING_PROMPT_NAMED.format(block=block, name=name, flavour=flavour)
        if use_name
        else GREETING_PROMPT.format(block=block, flavour=flavour)
    )
    system += _true_fact(fallback, voice_names)
    if persona:
        system = f"{persona.strip()} {system}"
    ask = f"It is {block}. Greet {name}." if use_name else f"It is {block}. Greet me."
    return system, ask


def _settle_name(phrase: str, name: str, use_name: bool) -> tuple[str, bool] | None:
    """The phrase with the saved name spelt as saved and whether the frontend must append it, or None when
    the greeting names the wrong person (or the right one twice) and the handwritten one is used instead."""
    # **The name at most once, wherever it falls.** Reported with a screenshot
    # (granite4.1:3b): "Braiden, nice to meet you under the stars, Brayden!".
    # The model spelt it right once and wrong once, as the *first* word, which
    # `_name_like_words` skips, so the exact match below passed the greeting
    # through with both. Every word is counted here, the opening one included:
    # two attempts at the name is not a slip to repair, it is a greeting that
    # names you twice, and the handwritten one is used instead.
    if name:
        mentions = _name_mentions(phrase, name)
        if len(mentions) > 1:
            return None
        if mentions and mentions[0].lower() != name.lower():
            phrase = re.sub(rf"\b{re.escape(mentions[0])}\b", name, phrase, count=1)

    # `append_name` tells the frontend whether to add the name itself. It only
    # does so when we asked for a named greeting and the model failed to use
    # one: so the name appears exactly once when wanted, and not at all on the
    # deliberately nameless ones.
    append_name = use_name
    if name:
        match = re.search(re.escape(name), phrase, re.IGNORECASE)
        if match:
            # Normalise to the spelling the user saved, in case the model
            # lower-cased it.
            phrase = phrase[: match.start()] + name + phrase[match.end() :]
            append_name = False
        else:
            phrase, fixed = _repair_misspelt_name(phrase, name)
            if fixed:
                append_name = False

    # **A greeting must never call the user by a name they did not save.**
    # Reported: "the model spelt my name wrong in the dashboard welcome
    # message." The exact-match normalisation above is the only thing that ever
    # touched the model's spelling, so a near miss, "Braden" for "Brayden" ,
    # sailed straight through it, and `append_name` stayed True on top, which
    # is how the banner ends up greeting two people.
    #
    # `_repair_misspelt_name` catches the near misses. This catches the rest: a
    # model that invents a different name entirely, or addresses someone when
    # no name is saved at all. There is no repairing that, so the handwritten
    # greeting is used instead, being greeted impersonally is a non-event, and
    # being greeted by the wrong name is the kind of small wrongness that makes
    # a person stop trusting everything else the app says.
    if _greets_a_stranger(phrase, name):
        return None
    return phrase, append_name


def _ai_greeting(config, ollama, block: str, fallback: dict, pressed: bool = False) -> dict:  # noqa: ANN001
    # The name is read from preferences here rather than trusted from the
    # client, so there is exactly one source of truth for it.
    name = str(config.get_preference("display_name", "") or "").strip()
    # Most greetings use the name, but not all, variety matters more than
    # rigid consistency here.
    use_name = bool(name) and random.random() < NAME_USE_CHANCE
    try:
        voice_names = _greeting_voice(config).names
    except Exception:  # noqa: BLE001  # no voice is no sheet
        voice_names = ()
    system, ask = _greeting_prompts(config, block, name, use_name, fallback, voice_names)
    stop = None
    try:
        with nullcontext() if pressed else deadline.background() as stop:
            reply = ollama.chat(
                deps.get_model_manager().utility_model(),
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": ask},
                ],
            )
    except Exception:  # noqa: BLE001  # any model failure degrades to fallback
        if stop is not None and model_gate.gave_way(stop):
            return {**fallback, "later": math.ceil(model_gate.RETRY_SECONDS)}
        return fallback

    cleaned = _clean_greeting(reply.get("content", "") if isinstance(reply, dict) else "")
    if not cleaned:
        return fallback
    phrase, mark = cleaned
    fact_text = str((fallback.get("fact") or {}).get("text", ""))
    if not greeting_reply.acceptable(phrase, mark, fact_text):
        return fallback
    settled = _settle_name(phrase, name, use_name)
    if settled is None:
        return fallback
    return {
        "greeting": settled[0],
        "punctuation": mark,
        "append_name": settled[1],
        "source": "ai",
        #: The reply carries the fact, so the banner does not say it twice.
        "fact": None,
    }


@router.get("/heatmap")
def heatmap(session: Session = Depends(get_session)) -> dict:
    """Daily note counts for the last ~year, for the activity heatmap.

    Returned oldest-first with the ISO date of the first day so the frontend
    can lay the weeks out without guessing.
    """
    today = utcnow().date()
    start = today - timedelta(days=HEATMAP_DAYS - 1)
    counts = [0] * HEATMAP_DAYS
    #: Only the day, as a column (see `stats`): 208 ms became a few on 5,000
    #: notes created within the year.
    #: Notes only, the one count the rest of the app shows (boards and drafts
    #: are Entry rows too: the heatmap said 77 beside 40).
    rows = insights_repo.created_since(session, utcnow() - timedelta(days=HEATMAP_DAYS))
    for created_at in rows:
        offset = (created_at.date() - start).days
        if 0 <= offset < HEATMAP_DAYS:
            counts[offset] += 1
    return {
        "start": start.isoformat(),
        "days": HEATMAP_DAYS,
        "counts": counts,
        "total": sum(counts),
        "busiest": max(counts) if counts else 0,
    }


@router.get("/day")
def day_digest_lines(now: str = "", refine: bool = False, session: Session = Depends(get_session)) -> dict:
    """The dashboard's day digest (`ai/day_digest.py`): each line a count or
    a quoted span, with no model. `now` (ISO 8601 with an offset) fixes the
    clock for a test; one that does not parse is ignored."""
    from tessellate.ai import day_digest

    clock = user_now(deps.get_config())
    try:
        given = datetime.fromisoformat(now) if now else None
    except ValueError:
        given = None
    if given is not None and given.tzinfo is not None:
        clock = given
    got = day_digest.compose(session, clock)
    if refine and chat_turn.model_may_run():
        #: One short call, never on a quote; Save power and a stopped model skip it.
        provider = deps.get_ollama()
        model = deps.get_model_manager().chat_model()

        cut = []

        def say(prompt: str) -> str:
            with deadline.background() as stop:
                try:
                    return provider.chat(model, [{"role": "user", "content": prompt}], mode=presets.BACKGROUND_MODE).get("content") or ""
                finally:
                    if model_gate.gave_way(stop):
                        cut.append(True)

        wait = model_gate.quiet_in()
        if wait:
            got["later"] = math.ceil(wait)
        else:
            lines = got["lines"]
            got["lines"] = _refine_within(lines, say)
            #: Cut, or still being written: the page asks again.
            flight = _REFINE_FLIGHT.get(tuple(line.get("text") or "" for line in lines))
            if cut or flight is not None:
                got["later"] = math.ceil(model_gate.RETRY_SECONDS)
    return got


#: The rewording in flight, by the engine's lines it rewords: a slow model
#: held `/insights/day?refine=1` for 6.6 s (INBOX 1848 c).
_REFINE_FLIGHT: dict[tuple, Future] = {}


def _refine_within(lines: list[dict], say) -> list[dict]:  # noqa: ANN001
    """The reworded lines if they come within `GREETING_WAIT`, the dashboard's
    model wait, else the engine's now. As `_greeting_within`: a late call is
    not cancelled, the next ask for the same lines takes its result, and no
    second starts while it runs. Lines that changed meanwhile drop it."""
    from tessellate.ai import day_digest

    key = tuple(line.get("text") or "" for line in lines)
    for other in [k for k in _REFINE_FLIGHT if k != key]:
        if _REFINE_FLIGHT[other].done():
            _REFINE_FLIGHT.pop(other, None)
    flight = _REFINE_FLIGHT.get(key)
    if flight is None:
        flight = jobs.future("day-digest-refine", day_digest.refine, lines, say)
        _REFINE_FLIGHT[key] = flight
    try:
        result = flight.result(timeout=GREETING_WAIT)
    except FutureTimeout:
        return lines
    except Exception:  # noqa: BLE001  # refine keeps the engine's lines on failure; this is belt and braces
        result = lines
    _REFINE_FLIGHT.pop(key, None)
    return result


@router.get("/patterns")
def patterns(unprompted: bool = False, session: Session = Depends(get_session)) -> dict:
    """The Patterns line (CHAT_PLAN decision 32): what the notes measure,
    each a count or a date with one fixed hedge, never a claim; Tidy and the
    dashboard show it. No model, nothing filed as a fact."""
    from tessellate.ai import insights

    if unprompted and adapt_feeds.quiet():
        return {"patterns": []}
    found = insights.from_session(session, user_now(deps.get_config()).date())
    found = found[: adapt_feeds.limit("insight", len(found))] if found else found
    known = insights.memory(session)
    return {"patterns": [insights.as_row(i, known) for i in found]}


@router.get("/remarks")
def remarks(unprompted: bool = False, session: Session = Depends(get_session)) -> dict:
    """What the companion could say about the notebook, best first
    (`composer_voice.remarks`, INBOX 743): a reminder due, a note from this
    day in an earlier year, an open item, a quiet day. Each carries a `key`
    (a hash of its words) so the page never says one twice, and the notes it
    names; no model, and private and binned notes are never read."""
    from tessellate.api import remarks_warm

    if not _personal(deps.get_config()):
        return {"remarks": []}
    # Warm, this built in 650 to 780 ms every call (L-general-120): kept until a write lands, the date
    # changes or five minutes pass (a due time moves with the clock). After a write it is rebuilt in the
    # background once the notebook is quiet (L-general-675), so this call is normally a memo read.
    found = remarks_warm.found_for(session, user_now(deps.get_config()))
    #: In a quiet hour only what the person set themselves (a reminder due) is said unasked.
    if unprompted and adapt_feeds.quiet():
        found = [r for r in found if r["kind"] == "due"]
    if found:
        companion_events.record("remark")  # something to say: a kind and a time, never the line (W31)
    return {"remarks": [{"text": r["text"].replace("**", ""), "key": r["key"], "kind": r["kind"], "sources": r["sources"], "fact": r["fact"], "ttl_days": r["ttl_days"], "act": r.get("act")} for r in found]}


@router.get("/today-line")
def today_line(seed: int = 0, session: Session = Depends(get_session)) -> dict:
    """The dashboard's line under the greeting, composed from the notebook
    (`composer_voice.today_line`): the wording and tail rotate with `seed`,
    the page draws a new one each visit and every few minutes. No model;
    private and binned notes are never read. `text` is empty for an empty
    notebook, so the page falls back to its counts."""
    from tessellate.ai import composer_voice
    from tessellate.repo import voice

    if not _personal(deps.get_config()):
        #: Off: the page shows its counts, as for a line with nothing to say.
        return {"text": "", "kind": "none", "sources": []}
    rows = voice.recent(session)
    #: The 120 rows are the sample the line names notes from; how many were
    #: written today and yesterday is counted in SQL, so a bulk import is not
    #: capped at the sample's size (audit 1028 S8).
    today = user_now(deps.get_config()).date()
    asked = [today.isoformat(), (today - timedelta(days=1)).isoformat()]
    counts = voice.written_on(session, today, asked)
    notes = voice.as_notes(session, rows)
    line = composer_voice.today_line(notes, today=today, seed=seed, counts=counts)
    #: Every other draw says what was written on this day in an earlier year,
    #: when something was (CHAT_PLAN P3), so the line is not always the count.
    from tessellate.api import remarks_proactive

    if line and seed % 2 == 1:
        line = remarks_proactive.on_this_day(session, today) or line
    if not line:
        #: An empty notebook is welcomed in words (CHAT_PLAN 1353), not left blank.
        from tessellate.api import chat_extra

        try:
            now = user_now(deps.get_config()).replace(tzinfo=None)
            voice = str(deps.get_config().get_preference("composer_voice", "natural") or "natural")
            text = chat_extra.welcome_line(session, now, voice=voice, seed=f"{seed}:{now.date()}", bare=True) if not notes else ""
        except Exception:  # noqa: BLE001  # the page falls back to its counts
            text = ""
        return {"text": text, "kind": "welcome" if text else "none", "sources": []}
    #: A title is quoted, not run into the sentence ("the latest “Shopping”").
    return {"text": re.sub(r"\*\*(.+?)\*\*", r"“\1”", line["text"]).replace("**", ""), "kind": line["kind"], "sources": line["sources"]}


class InsightVerdict(BaseModel):
    """An insight line as the page has it, with what the person said of it
    (CHAT_PLAN decision 60)."""

    rule: str = Field(max_length=20)
    text: str = Field(default="", max_length=2000)
    note_ids: list[int] = Field(default_factory=list, max_length=200)
    slots: dict = Field(default_factory=dict)


@router.post("/confirm", status_code=201)
def confirm_insight(body: InsightVerdict, session: Session = Depends(get_session)) -> dict:
    """Confirm: the insight is written as a fact the person vouched for,
    "..., as you told me on <date>.", and said that way from the next turn on."""
    from tessellate.ai import insights

    try:
        done = insights.confirm(session, body.model_dump(), user_now(deps.get_config()).date())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session.commit()
    return done


@router.post("/dismiss", status_code=201)
def dismiss_insight(body: InsightVerdict, session: Session = Depends(get_session)) -> dict:
    """Not right: this insight and its near-variants are not shown again."""
    from tessellate.ai import insights

    try:
        done = insights.dismiss(session, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session.commit()
    return done


@router.post("/done", status_code=201)
def done_insight(body: InsightVerdict, session: Session = Depends(get_session)) -> dict:
    """Done: a plan line is finished. Its confirmed fact is removed and it,
    with its variants, is not shown again (INBOX 1412)."""
    from tessellate.ai import insights

    try:
        result = insights.done(session, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session.commit()
    return result


# --- Confirmed patterns, managed (CHAT_PLAN B9) --------------------------------------------
# The owner, 2026-11-05: "also is there a way to edit or managed confirmed
# patterns??". Settings, What it remembers lists them; the Patterns line's
# menu reaches the same four routes. Every one reads through the notes it
# rests on, so when none can be opened (private, binned, another space) it is a 404.


class ConfirmedEdit(BaseModel):
    """The person's own wording, or the subject it also answers under."""

    sentence: str | None = Field(default=None, max_length=300)
    subject: str | None = Field(default=None, max_length=80)


def _confirmed_or_404(session: Session, fact_id: int):  # noqa: ANN202
    from tessellate.ai import insights

    found = insights.shown_confirmed(session, fact_id)
    if not found:
        raise HTTPException(status_code=404, detail="That confirmed pattern could not be found.")
    return found[0]


#: One page of confirmed patterns: they grow with each Yes the person gives.
CONFIRMED_PAGE_SIZE = 200


@router.get("/confirmed")
def list_confirmed(
    response: Response,
    limit: int = Query(default=CONFIRMED_PAGE_SIZE, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """The confirmed patterns the person can open, newest first, a page at a
    time; `X-Total-Count` says how many there are, `X-Next-Cursor` where the next page starts."""
    from tessellate.ai import insights, insights_twins

    offset = paging.start(cursor, offset)
    rows = insights.shown_confirmed(session)
    response.headers["X-Total-Count"] = str(len(rows))
    paging.finish(response, offset, limit, len(rows))
    items = [{**insights.confirmed_json(session, row), "twins": insights_twins.twins_of(row, rows)} for row in rows[offset : offset + limit]]
    return {"items": items, "total": len(rows)}


@router.patch("/confirmed/{fact_id}")
def edit_confirmed(fact_id: int, body: ConfirmedEdit, session: Session = Depends(get_session)) -> dict:
    """Edit: said in the person's words from the next turn on."""
    from tessellate.ai import insights

    row = _confirmed_or_404(session, fact_id)
    try:
        insights.edit_confirmed(session, row, body.sentence, body.subject)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    session.commit()
    return insights.confirmed_json(session, row)


@router.delete("/confirmed/{fact_id}")
def remove_confirmed(fact_id: int, session: Session = Depends(get_session)) -> dict:
    """Remove: a soft delete; the pattern may be shown, and confirmed, again."""
    from tessellate.core.database import utcnow

    row = _confirmed_or_404(session, fact_id)
    row.deleted_at = utcnow()
    session.commit()
    return {"id": fact_id}


@router.post("/confirmed/{fact_id}/restore")
def restore_confirmed(fact_id: int, session: Session = Depends(get_session)) -> dict:
    """Undo of Remove and of Not right: the confirmed fact is back, and one
    confirmed again under the same key in between goes (`replaced`)."""
    from tessellate.ai import insights

    row = insights.removed_confirmed(session, fact_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That confirmed pattern is not removed.")
    replaced = insights.restore_confirmed(session, row)
    session.commit()
    return {**insights.confirmed_json(session, row), "replaced": replaced}


@router.post("/confirmed/{fact_id}/dismiss", status_code=201)
def dismiss_confirmed(fact_id: int, session: Session = Depends(get_session)) -> dict:
    """Not right: removed, and the pattern and its variants not shown again."""
    from tessellate.ai import insights

    row = _confirmed_or_404(session, fact_id)
    ids = insights.dismiss_confirmed(session, row)
    session.commit()
    return {"id": fact_id, "correction_ids": ids}


@router.get("/tag-cloud")
def tag_cloud(session: Session = Depends(get_session)) -> list[dict]:
    """Every tag with its frequency, most-used first, for a weighted cloud.

    Was its own independent full-entry scan + tag-JSON decode, duplicating
    `tags_repo.counts`, the same computation, run twice in two places.
    """
    ordered = tags_repo.counts(session).items()
    return [{"tag": tag, "count": count} for tag, count in list(ordered)[:60]]


@router.get("/on-this-day")
def on_this_day(session: Session = Depends(get_session)) -> list[dict]:
    """Notes captured on today's date in earlier months/years, a gentle
    resurfacing of old thoughts (from the original idea doc).

    **Not called by this app's own frontend, and that is a decision, not an
    oversight** (INBOX 261, found by `scratchpad/probe_dead_routes.py`, which
    lists every route no `frontend/js/*.js` names). The dashboard's widget
    filters `allEntries` in the browser: one fewer request, and correct once
    the notebook has finished paging in. This stays for anything that talks
    to the app over HTTP rather than through the bundled page, and this
    paragraph is here so the next scan does not re-open the question.

    The day-of-month and "at least 28 days old" checks used to load every
    non-deleted entry and filter in a Python loop; SQLite does both in the
    WHERE clause instead now, so only matching rows are ever hydrated into
    ORM objects. Also now excludes private notes, every other view in this
    app does (search, timeline, embeddings...), and this one, uniquely,
    read `entry.content` straight off the column, which is ciphertext for a
    private note, not the private-note placeholder every other surface uses.
    """
    now = utcnow()
    #: The five it answers with, read as five (ARCH-13): every match was
    #: hydrated, about a thirtieth of the notebook, to keep five.
    matched_entries = insights_repo.on_this_day(session, now, limit=5)
    category_names = manager.bulk_category_names(session, matched_entries)

    matches = [
        {
            "id": entry.id,
            "content": entry.content,
            "category": category_names.get(entry.category_id, manager.UNCATEGORISED),
            "created_at": entry.created_at.isoformat(),
        }
        for entry in matched_entries
    ]
    return matches[:5]


#: The digest's own instruction. `{today}` is filled in per request by
#: `digest_question`, on the user's own clock.
#:
#: **Dates, not a ban on time words.** Reported 2026-09-23: a note written the
#: day before that said "tonight" came back as "you have work tonight". The
#: model was never told when a note was written or what today is, so
#: "tonight" could only mean tonight. A previous pass told it to use no time
#: references at all, which a small model cannot do while summarising notes
#: that are full of them. Each note now carries its date
#: (`librarian._written_hint`) and this names today, so the words can be read
#: against the right day and a past one said as past.
#:
#: The greeting is asked against here and taken off afterwards
#: (`answer_trim`), because a small model writes it anyway.
DIGEST_QUESTION = (
    "Today is {today}. Give me a short digest of what I saved in the last "
    "seven days, grouped by topic, calling out anything that looks important "
    "or unfinished. Each note shows the day it was written: read words like "
    "'tonight', 'tomorrow' or 'next week' against the day it was written, not "
    "today, and say anything that has already happened in the past tense or "
    "by its date. Start with the digest itself: no greeting, and no sentence "
    "announcing it."
)


def _long_date(when: datetime) -> str:
    """"Wednesday 23 September 2026". Spelled out, because a small model
    reasons about "Tuesday" far more reliably than about "2026-09-22", and
    built by hand because `%-d` does not exist on Windows."""
    return f"{when:%A} {when.day} {when:%B %Y}"


def _written_label(created_at: datetime | None, zone) -> str:  # noqa: ANN001
    """The day a note was written, on the user's own clock.

    Stored in UTC (SQLite hands a naive value back), shown in the zone the
    user reads: a note saved at 11pm is that day's note, not tomorrow's.
    """
    if created_at is None:
        return ""
    created_at = clock.aware_utc(created_at)
    return _long_date(created_at.astimezone(zone))


def digest_question(session: Session) -> str:
    """The digest instruction for right now, with its structure sentence."""
    today = user_now(deps.get_config())
    from tessellate.ai import review_digest

    return DIGEST_QUESTION.format(today=_long_date(today)) + digest_structure_note(session) + review_digest.reminder_note(session, today)


def _digest_notes(session: Session) -> list[dict]:
    # The user's clock, not `utcnow()`: the digest's other halves (the
    # question's date, the composed week) read `user_now`, and a cutoff on a
    # second clock disagreed with them (CI went red once the fixed test clock
    # was more than 7 days behind the real one).
    now = user_now(deps.get_config())
    cutoff = (now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)) - timedelta(days=7)
    # `is_private == False`: this content is handed straight to the AI, and a
    # private note's `content` column is ciphertext at rest, sending it here
    # put encrypted bytes in the model's prompt (and, since the model doesn't
    # know that, sometimes into the digest text a user then reads). Every
    # other surface that feeds the AI already excludes private notes;
    # `digest_structure_note` below does too for its own sentence, this was
    # the one place a private note's row still reached the model.
    entries = insights_repo.shared_since(session, cutoff, limit=30)
    category_names = manager.bulk_category_names(session, entries)
    zone = now.tzinfo
    time_words = manager.entry_dates_bulk(session, [e.id for e in entries])
    return [
        {
            "content": e.content,
            "category": category_names.get(e.category_id, manager.UNCATEGORISED),
            "written": _written_label(e.created_at, zone),
            "dates": [
                f'"{d.phrase}" meant {d.at:%A} {d.at.day} {d.at:%B %Y}, {days_from_today(d.at.date(), now.date())}'
                for d in time_words.get(e.id, [])
            ],
        }
        for e in entries
    ]


def digest_structure_note(session: Session) -> str:
    """One sentence about how this week's notes sit in the notebook, or "".

    The digest could see the week's notes and their categories and nothing
    else: which means it could summarise *what* you wrote and never notice
    that five of those notes are joined to nothing, or that three of them
    landed in the same corner of the notebook. That is the thing a weekly recap
    is actually for, and it is exactly what the graph knows.

    Deliberately **facts, not adjectives**: counts the model can repeat and the
    user can verify by clicking, rather than a judgement it would have to take
    on trust. And deliberately one sentence, this rides in the prompt of a
    background job on a utility model, and §11a's budget applies here as much
    as anywhere.
    """
    cutoff = utcnow() - timedelta(days=7)
    fresh = insights_repo.shared_since(session, cutoff)
    if not fresh:
        return ""
    index = paths.build(session, include_private=False)
    loose = set(paths.orphans(index))
    unconnected = [entry for entry in fresh if entry.id in loose]
    if not unconnected:
        return (
            f" Every one of this week's {len(fresh)} notes is connected to "
            "something else in the notebook, say so briefly, it is worth "
            "knowing."
        )
    return (
        f" Of this week's {len(fresh)} notes, {len(unconnected)} are connected "
        "to nothing else in the notebook, no link, no reply, no shared tag. "
        "Mention that count and name one or two of them, so they can be tied "
        "in. Do not guess at connections that are not there."
    )


def composed_week(session: Session) -> str:
    """The weekly digest with no model, from the rows (`review_digest.week`)."""
    from tessellate.ai import review_digest

    return review_digest.week(session, user_now(deps.get_config()))


#: What a digest composed with no model is captioned (CHAT_PLAN P7).
NO_AI_LABEL = "Your notes, no AI"


@router.post("/digest/stream")
def weekly_digest_stream(session: Session = Depends(get_session)) -> StreamingResponse:
    """The weekly digest, streamed token by token (NDJSON).

    Same content as POST /digest, this one just arrives progressively, so a
    slow local model shows words instead of a spinner.
    """
    notes = _digest_notes(session)
    config = deps.get_config()
    ollama = deps.get_ollama()
    model_manager = deps.get_model_manager()

    def lines() -> Iterator[str]:
        def event(payload: dict) -> str:
            return json.dumps(payload) + "\n"

        if not notes:
            yield event({"type": "answer", "delta": composer_compose.said_plain("none_week")})
            yield event({"type": "done", "cacheable": True})
            return
        if not ollama.is_running():
            #: With no model the composer says the week (owner-1026b K3); not
            #: cached, so a model, once on, writes the next one.
            yield event({"type": "source", "label": NO_AI_LABEL})
            yield event({"type": "answer", "delta": composed_week(session)})
            yield event({"type": "done", "cacheable": False})
            return

        digest_style = config.get_preference("communication_style", "friendly")
        digest_persona = librarian.resolve_persona_prompt(None, config)
        messages = librarian.build_messages(
            digest_question(session),
            notes,
            style=digest_style,
            profile="",
            persona_prompt=digest_persona,
            # The digest is the worst case for an unbudgeted prompt: it hands
            # over a week of notes at once, so "however many turned up" was
            # never a number anyone checked. Budgeted against the utility
            # model, which is what streams it below, and which is often the
            # *small* model, with the smallest window in the app.
            budget=librarian.plan_budget(
                model_manager.utility_model(), ollama, digest_style, "", digest_persona
            ),
        )
        answer = []
        try:
            for piece in ollama.chat_stream(model_manager.utility_model(), messages):
                if "content_delta" in piece:
                    answer.append(piece["content_delta"])
                    yield event({"type": "answer", "delta": piece["content_delta"]})
                elif "thinking_delta" in piece:
                    yield event({"type": "thinking", "delta": piece["thinking_delta"]})
        except OllamaError:
            #: A server up with no model that can answer: the composed week,
            #: unless the model had already started on its own.
            said = f"\n\n{librarian.OFFLINE_MESSAGE}" if answer else composed_week(session)
            if not answer:
                yield event({"type": "source", "label": NO_AI_LABEL})
            yield event({"type": "answer", "delta": said})
            yield event({"type": "done", "cacheable": False})
            return
        #: The greeting and the announcement come off, the same trim and the
        #: same event the chat stream sends (`routes_chat`): the widget has
        #: already drawn the untrimmed words, so it gets the finished text
        #: once and repaints, rather than a filter on every delta. Only when
        #: something was taken, so an ordinary digest costs no extra event.
        raw = "".join(answer)
        trimmed = trim_assistant_padding(raw)
        if trimmed != raw:
            yield event({"type": "answer_final", "text": trimmed})
        yield event({"type": "done", "cacheable": True})

    #: L-documents-96: an async wrapper, or a closed tab leaves the model writing the week to the end.
    stop = activity.StopEvent()
    return StreamingResponse(
        stop_when_gone(stop, activity.tracked_stream("generation", "Writing the weekly digest", lines(), stop_event=stop)),
        media_type="application/x-ndjson",
    )


@router.post("/digest")
def weekly_digest(session: Session = Depends(get_session)) -> dict:
    """An on-demand AI recap of the last 7 days (reads only).

    **Superseded on the dashboard by `/insights/digest/stream`**, which says
    the same thing a token at a time instead of after a long silence, and is
    what the widget calls (INBOX 261). Kept rather than deleted because it is
    the one shape a caller that cannot read an event stream can use, and
    because the two share `_digest_notes` below, so it costs a function call
    to keep and a second code path to reimplement later.
    """
    notes = _digest_notes(session)
    if not notes:
        # A real, stable fact, safe for the UI to cache for the day.
        return {
            "digest": "Nothing was saved in the last 7 days.",
            "thinking": None,
            "cacheable": True,
        }

    config = deps.get_config()
    # Only a genuine AI answer is worth caching: with no model the digest is
    # the composed week (owner-1026b K3), which a model, once on, replaces.
    ollama_running = deps.get_ollama().is_running()
    if not ollama_running:
        return {"digest": composed_week(session), "thinking": None, "cacheable": False, "source": NO_AI_LABEL}
    digest, thinking = librarian.answer(
        digest_question(session),
        notes,
        deps.get_model_manager(),
        deps.get_ollama(),
        style=config.get_preference("communication_style", "friendly"),
        persona_prompt=None,
        use_utility_model=True,  # a background job, keep the chat model free
    )
    # The same trim the stream applies (see there).
    return {
        "digest": trim_assistant_padding(digest),
        "thinking": thinking,
        "cacheable": ollama_running,
    }
