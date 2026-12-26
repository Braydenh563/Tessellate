"""Split out of `chat_service.py` so that file stays under its size line: the voice settings, the assist step, the web-search answer and the tool-read events of a streamed turn.

Moved whole, behaviour unchanged. Names tests patch on `chat_service` are
read back through `_cs()` at call time so the patch still takes effect.
"""
from __future__ import annotations

import logging
import sys
import time
from collections.abc import Iterator

from tessellate.ai import (
    composer,
    composer_compose,
    composer_digest,
    composer_lists,
    context,
    fact_check,
    greeting_voice,
    intent,
    librarian,
    persona_scope,
    tool_say_lists,
)
from tessellate.api import chat_chips, chat_nearest
from tessellate.api.chat_request import _StreamRequest
from tessellate.api.chat_said import _filed_or_counted_events, _reminder_window, _said_events
from tessellate.api.chat_turn import _composed_support
from tessellate.api.chat_web import WEB_PAGES, _home_place, _unmatched_recents, _web_page_row
from tessellate.core import deps, jobs
from tessellate.core.config import user_now


def _cs():  # noqa: ANN202
    """`chat_service` read at call time, from `sys.modules` (it imports this module, so no import statement points back)."""
    return sys.modules["tessellate.api.chat_service"]



def _answer_voice() -> str:
    """The voice an answer with no model is said in (CHAT_PLAN decision 72),
    the `composer_voice` preference: "natural" (Warm and concise, the
    default), "professional" (Neutral), "playful" or "plain"."""
    from tessellate.ai import needle_provider

    return value if (value := needle_provider.voice_now()) in ("natural", "professional", "playful", "plain") else "natural"


def _chat_voice(req: _StreamRequest) -> str:
    """The voice this turn is composed in: the Settings choice, unless it is
    the default and the chat's persona asks for another by its own words
    ("a witty pirate" is playful, a precise archivist formal; CHAT_PLAN
    1353). The built-in persona asks for nothing."""
    chosen = _cs()._answer_voice()
    prompt = req.persona_prompt
    if chosen != "natural" or not prompt or str(prompt).startswith(str(librarian.DEFAULT_PERSONA)):
        return chosen
    return composer_compose.persona_cue(prompt) or chosen


def _composer_voice() -> str:
    """The composer's own register for the same choice: it has two, so
    Playful joins with Natural's words and Plain with Professional's."""
    return {"playful": "natural", "plain": "professional"}.get(_cs()._answer_voice(), _cs()._answer_voice())


def _composer_style() -> str:
    """The answer length preference ("friendly", "concise" or "detailed"), the
    same one the model is told (`chat_pool`), so both answer at one length."""
    return str(deps.get_config().get_preference("communication_style", "friendly"))


def _meaning_off() -> bool:
    """Search by meaning is not installed (or its engine is gone), so a miss
    read words only for good, not for a few seconds (E30)."""
    try:
        from tessellate.ai import embeddings as embedding_service

        backend = deps.get_embeddings()
        models = getattr(backend, "_models", None)
        if models is None or models.embedding_backend() == "ollama":
            return False
        return not embedding_service._package_present() and type(backend).embed_text is embedding_service.EmbeddingService.embed_text
    except Exception:  # noqa: BLE001  # no backend is a state, not an error
        logging.getLogger(__name__).debug("_meaning_off: no backend is a state, not an error", exc_info=True)
        return False


def _composer_embed():  # noqa: ANN202
    """The embedder's `embed_many` when a backend is ready, else None: the
    composer then measures meaning by shared words (INBOX 725, embeddings
    optional by decision)."""
    try:
        embeddings = deps.get_embeddings()
        return embeddings.embed_many if embeddings is not None and embeddings.is_ready() else None
    except Exception:  # noqa: BLE001  # no backend is a state, not an error
        logging.getLogger(__name__).debug("_composer_embed: no backend is a state, not an error", exc_info=True)
        return None


def _notes_share(req, prepared: dict) -> int | None:  # noqa: ANN001
    """The notes' share of this turn's model window, in characters, or None
    when the model's window is not known (the brief keeps its fixed size)."""
    try:
        budget = librarian.plan_budget(
            req.model_manager.chat_model(), req.ollama, prepared["style"], prepared["profile"], req.persona_prompt, req.mode
        )
        return budget.notes_chars if budget else None
    except Exception:  # noqa: BLE001  # no window is a state, not an error
        logging.getLogger("tessellate.chat").debug("brief: no window size", exc_info=True)
        return None


def _draft(req: _StreamRequest, prepared: dict) -> dict | None:
    """The answer shown while the model wakes: the one the app gives with no model, from the same function. It was `composer.compose` bare, and led "when is the Harbor launch?" with a note about bread
    where the no-model answer said the date (audit 2026-12-22 a1 harness)."""
    try:
        result, follow, *_ = _cs()._composed_result(req, {**prepared, "drafting": True})
        return {**result, "follow": follow}
    except Exception:  # noqa: BLE001  # no draft; the model answers
        logging.getLogger("tessellate.chat").exception("chat: the draft could not be composed")
        return None


def _not_for_the_composer(req: _StreamRequest, prepared: dict) -> bool:
    """The turns `_assist` leaves alone (its docstring), and a continued answer: its own words are on screen."""
    return bool(
        req.skill
        or prepared["stats"] is not None
        or not prepared["notes"]
        or not intent.needs_retrieval(prepared["intent"])
        or req.images_raw
        or req.body.continue_from
        or librarian.PICTURE_ASK.search(req.question or "")
    )


def _kept_text(req: _StreamRequest, draft: dict) -> str:
    """What a failed model leaves: the draft, or where the no-model answer would show the closest note in place of
    a miss, that ("how is council tax paid?" kept "None of your notes give a price." over the note that says)."""
    try:
        follow = draft.get("follow")
        result = chat_nearest.off_subject(req, draft, follow, composer._words)  # noqa: SLF001
        missed = not result.get("grounding") and not result.get("answered")
        nearest = chat_nearest.instead_of_a_miss(req, result, follow, missed, composer._words)  # noqa: SLF001
    except Exception:  # noqa: BLE001  # the draft as it is
        logging.getLogger("tessellate.chat").exception("chat: the closest note could not be read")
        return draft["text"]
    return nearest[0]["delta"] if nearest else result["text"]


def _assist(req: _StreamRequest, prepared: dict) -> None:
    """The composer's two parts in a turn a model answers (CHAT_PLAN, "the
    composer everywhere" 9 and 10; the owner, 2026-10-06: "ai should still be
    the core when it is available, but the composer should be used to lessen
    the load ... as well as cheapen the run cost of the ai").

    `prepared["preview"]`: the composed answer, sent before the model's first
    token and replaced by it (`composed_preview`). `prepared["model_notes"]`:
    the notes cut to the parts on the question (`composer.brief`), what the
    model reads; `prepared["notes"]` stays whole, since grounding the model's
    answer and saving the turn read the notes as they are.

    Neither for a skill or plan run (its steps read the notes their own way),
    a counted answer, small talk, a "newest notes" question, a picture asked
    about or attached (the composer reads words, and the model is asked about
    what it sees), or a turn with nothing retrieved.
    """
    prepared["model_notes"] = [] if _unmatched_recents(req, prepared) else prepared["notes"]
    prepared["preview"] = None
    prepared["fallback_text"] = ""
    if _not_for_the_composer(req, prepared):
        return
    recent = str(prepared.get("search_mode") or "").endswith("recent")
    embed = _composer_embed()
    try:
        composed = composer.compose(
            req.question, prepared["notes"], today=user_now(deps.get_config()).date(), recent=recent, embed=embed,
            voice=_composer_voice(),
            register=_cs()._chat_voice(req),
            style=_composer_style(),
        )
        packed = composer.brief(
            req.question, prepared["notes"], recent=recent, embed=embed, composed=composed,
            notes_chars=_notes_share(req, prepared),
        )
    except Exception:  # noqa: BLE001  # the model answers from the notes as they are
        logging.getLogger("tessellate.chat").exception("chat: the composer's brief failed")
        return
    draft = _draft(req, prepared)
    #: Kept for a model that fails whether or not it is shown ahead of the model: a draft too weakly
    #: quoted to flash is still the answer the app gives with no model, never an error-only bubble.
    prepared["fallback_text"] = _kept_text(req, draft) if draft else ""
    if draft and chat_chips.shows_first(draft):
        prepared["preview"] = {
            "type": "composed_preview",
            "text": draft["text"],
            "grounding": draft["grounding"],
            "support": _composed_support(draft),
            "next": draft["next"],
        }
    if packed and packed["shortened"]:
        prepared["model_notes"] = packed["notes"]
        prepared["marks"] = packed["marks"]
        prepared["brief"] = {
            "before": packed["chars_before"] // context.CHARS_PER_TOKEN,
            "after": packed["chars_after"] // context.CHARS_PER_TOKEN,
        }


#: One shared deadline for reading the hits, so three slow pages cost about
#: this and not three times a page's own timeout (audit 1030 A4: 14.7 s).
WEB_PAGES_DEADLINE = 6.0


def _web_pages(websearch, results: list[dict]) -> list[dict]:  # noqa: ANN001
    """The top hits read as pages, in parallel under one deadline, each a
    source of kind "web"; a page that cannot be read is skipped. When none
    reads, the engine's own snippets stand in for the pages (they are the
    search's answer), so a down page never turns results into "nothing"."""
    hits = results[:WEB_PAGES]

    def read(hit: dict) -> dict | None:
        try:
            return websearch.fetch_readable_cached(str(hit.get("url") or ""))
        except websearch.WebSearchError:
            return None

    futures = [jobs.future("web page", read, hit) for hit in hits]
    deadline = time.monotonic() + _cs().WEB_PAGES_DEADLINE
    pages: list[dict] = []
    for i, (hit, future) in enumerate(zip(hits, futures)):
        try:
            page = future.result(timeout=max(0.0, deadline - time.monotonic()))
        except Exception as exc:  # noqa: BLE001  # a late or failed read is skipped
            logging.getLogger("tessellate.chat").info("chat: web page %s skipped: %s", hit.get("url"), type(exc).__name__)
            continue
        row = _web_page_row(i, hit, page) if page else None
        if row:
            pages.append(row)
    if pages:
        return pages
    #: No page read: the snippets, each cited by its address.
    for i, hit in enumerate(hits):
        snippet = " ".join(str(hit.get("snippet") or "").split())
        if snippet:
            row = _web_page_row(i, hit, {"url": hit.get("url"), "title": hit.get("title"), "domain": hit.get("domain", ""), "text": snippet})
            if row:
                pages.append(row)
    return pages


def _web_answer(req: _StreamRequest, question: str) -> tuple[dict, list[dict]] | None:
    """An answer composed from web pages (CHAT_PLAN decision 37, the second
    half): the search the agent's `web_search` uses, the top pages read as
    text (`fetch_readable_cached`, the reader's own checks), each page a
    source of kind "web" cited by its address. None when nothing answers."""
    from tessellate.search import web_expand, websearch

    config = deps.get_config()
    searxng_url, provider = websearch.settings_from(config)
    try:
        results = web_expand.search(config, composer_digest.web_query(question, _home_place(config)), limit=5, searxng_url=searxng_url or None, provider=provider)
    except websearch.WebSearchError as exc:
        #: One line: a refused optional service (SearXNG not running) is not a bug.
        logging.getLogger("tessellate.chat").info("chat: web search failed for a composed answer: %s", exc)
        req.web_down = str(exc)
        return None
    pages = _cs()._web_pages(websearch, results)
    if not pages:
        return None
    composed = composer.compose(question, pages, today=user_now(deps.get_config()).date(), voice=_composer_voice(), style=_composer_style())
    #: Decision 66: pages found are always an answer, in decision 70's shape,
    #: the composer's best span of each page first.
    result = composer_digest.web(question, pages, composed)
    if result is None:
        return None
    sources = [{"title": p["content"].split("\n", 1)[0], "url": p["url"], "domain": p["domain"], "snippet": p["snippet"]} for p in pages]
    return result, sources


def _web_events(result: dict, sources: list[dict]) -> Iterator[dict]:
    yield {"type": "answer", "delta": result["text"]}
    yield {
        "type": "grounding",
        "sentences": result["grounding"],
        "next": result["next"],
        "support": _composed_support(result),
        "exact": True,
    }
    #: The pages read, for the scrollable list inside the bubble.
    yield {"type": "web_sources", "sources": sources}


def _notes_answer_due(req: _StreamRequest, tool: str, result: object, notes: list | None) -> bool:
    """A "what is due" question with nothing waiting in Reminders and a day
    ahead in the notes: the notes' computed answer wins over "You have no
    reminders waiting" (CHAT_PLAN Phase 6 P13; measured 2026-10-18)."""
    if tool != "list_reminders" or composer_lists.computed_kind(req.question or "") not in ("dates", "due_for") or not isinstance(result, dict):
        return False
    if any(not r.get("done") for r in result.get("reminders") or []):
        return False
    return composer_lists.holds_days(notes or [], user_now(deps.get_config()).date()) or _goal_days_wait(req.session)


def _goal_days_wait(session) -> bool:  # noqa: ANN001
    """An open goal with a target day is on the agenda too (L-chat-281), so the composer answers."""
    from tessellate.ai import composer_plan
    from tessellate.repo import goals as goals_repo

    return bool(composer_plan.open_goal_days(goals_repo.page(session, state="open")["goals"]))


def _reminder_window_args(tool: str, asked: str, now, drawn):  # noqa: ANN001
    """`(say args, drawn)`: only a question that says "reminders" is cut to its window; "what is due this week" lists what waits (1324)."""
    within = _reminder_window(asked, now) if tool == "list_reminders" and "remind" in asked.lower() else None
    return ({"within": within}, None) if within else ({}, drawn)


def _tool_read_events(req: _StreamRequest, notes: list | None = None) -> list[dict]:
    """A read tool run with no model (decision 59, steps 1 and 2): the reading
    names the tool (`reading.tool_of`), Chat runs it with no arguments, and
    the realiser says it in one line and draws it in its form. Empty when the
    sentence names no such tool, so the composer answers as before."""
    from tessellate.ai import (
        act_registry,
        composer_slots,
        question_noise,
        reading,
        realise,
        tool_say,
    )
    from tessellate.ai import tools as agent_tools

    now = user_now(deps.get_config())
    #: Read as repaired: "shwo me evry tag i hav plz" is the tag list, as
    #: "list my tags" is (the routing gold, `fixtures/composer/routing_1011.json`).
    asked = question_noise.repair(question_noise.tidy(req.question or ""))
    early = _filed_or_counted_events(req, asked, now)
    if early:
        return early
    got = reading.read(asked, now=now, context={"birthday": b} if (b := str(deps.get_config().get_preference("birthday", "") or "")) else None)
    if got.tool not in act_registry.NO_MODEL_READS or got.intent in act_registry.ACTS or composer_slots.asks_state(asked):
        return []  # "which tasks are done" is a checklist's state (E21), never the reminders list
    result = agent_tools.execute_tool(req.session, got.tool, tool_say_lists.read_args(got.tool, asked))
    if _notes_answer_due(req, got.tool, result, notes):
        return []
    drawn = realise.tool_answer(got.tool, result, now.date())
    #: Said with its links to what it lists and the place to open
    #: (`tool_say`); a chart, when the counts make one, stands for the table.
    say_args, drawn = _reminder_window_args(got.tool, asked, now, drawn)
    said = tool_say.say(got.tool, result, {**say_args, **tool_say.form_args(got.tool, asked)}, now.date())
    chart = drawn["chart"] if drawn else None
    #: A window's rows are the count the engine said ("You have 2 reminders
    #: this week", or none), not the whole list's total.
    counts = fact_check.said_counts(said["lead"]) if "within" in say_args else fact_check.result_counts(got.tool, result)
    out = _said_events(said["lead"], "\n\n".join(p for p in ("" if chart else said["body"], said["chips"]) if p), counts)
    if chart:
        out.append({"type": "chart", "chart": chart})
    return out


#: Here, below both the composed and the offline paths, so neither imports the other for it.
def _persona_voice(req: _StreamRequest) -> greeting_voice.Voice:
    """The chat's persona voice, read from its prompt and name as the greeting is."""
    config = deps.get_config()
    name = req.body.persona or str(config.get_preference("active_persona", "Atlas"))
    #: An ask for an edit or a rewrite stays plain unless it names a persona.
    asked = req.body.persona_asked and req.body.persona
    return greeting_voice.voice_of(*persona_scope.for_request(None if asked else req.question, name, config))
