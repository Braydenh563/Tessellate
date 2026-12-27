"""The route's side of `ai/composer_extra.py` (INBOX 1351): load the notes and
reminders a study, plan or calculation answer reads, and turn its reply into
stream events. Kept out of `routes_chat.py`, which is large enough."""

from __future__ import annotations

import logging
import re
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import act_registry, activity, composer_cancel, composer_kinds, composer_thennow, composer_extra, composer_suggest, composer_talk, composer_web, forms, query_answer, query_say, realise, room_ask, run_query, set_summary, which_one
from tessellate.ai import composer_digest_sentences, told_days, told_when, of_whom
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.ai.tools import tool_records
from tessellate.ai.tools._common import _visible
from tessellate.api import chat_layout, chat_table_gate
from tessellate.api import chat_moved
from tessellate.api.chat_loaders import _boards, _documents, _documents_made, _documents_of, _documents_read, _goals, _links, _near, _notes, _older_open, _open_more, _open_said, _reminders  # noqa: F401  (re-exported: callers and tests read them here)
from tessellate.api.chat_loaders import _wall
from tessellate.core import deps, first_line
from tessellate.core.config import user_now, week_first_day
from tessellate.core.database import Entry
from tessellate.entry import manager_text, private_space
from tessellate.repo import categories as categories_repo
from tessellate.repo import chat_pool as chat_pool_repo
from tessellate.repo import notes as notes_repo
from tessellate.search.query import undated, understand

log = logging.getLogger("tessellate.chat")


def persona_talk(question: str, persona: tuple[str, ...], recent: list[str], seed: str) -> str:
    """Small talk ("hii", "thanks", "how are you", "bye") in the persona's own
    voice, never the person's spelling back (the owner 2026-12-13); "" for Atlas
    or any other turn (`ai/persona_smalltalk`)."""
    from tessellate.ai import composer_smalltalk, persona_smalltalk

    hour = user_now(deps.get_config()).hour
    return persona_smalltalk.line(composer_smalltalk.social_kind(question), persona, question, recent, seed, hour) if persona else ""


def casual_greeting(question: str, voice: str, recent: list[str], seed: str, history: list[dict] | None, persona: tuple[str, ...] = ()) -> str:
    """A tapped hello ("heyy", "yo") answered in a line in the person's own
    register, with no status report, card or link (INBOX 1749); "" for a
    written hello, which keeps the welcome."""
    from tessellate.ai import address, composer_remark, composer_smalltalk, intent, question_noise

    #: A greeting that leads a request ("hey what's been happening?") is the request's, not a hello.
    if intent.classify(question) != intent.SMALLTALK:
        return ""
    if composer_smalltalk.social_kind(question) not in ("greeting", "morning") or composer_remark.register(question) != "casual" or not composer_remark.bare_hello(question):
        return ""
    if said := persona_talk(question, persona, recent, seed):
        return said
    line = composer_remark.casual_hello(question, voice, recent, seed, asked_how=question_noise.asks_how(question))
    how = composer_smalltalk.hello_how(question, voice, [line, *recent], seed)
    return address.greet(" ".join(p for p in (line, how) if p), address.name_of(deps.get_config()), history)


_PATTERNS = re.compile(
    r"^(?:what|which|anything)\b.*\b(?:keeps?|keep) coming up\b|\bany (?:patterns?|trends?)\b|\bwhat (?:patterns?|trends?)\b"
    r"|\b(?:recurring|repeated|repeating) (?:themes?|topics?|subjects?)\b|\bwhat do i keep (?:writing|mentioning)\b",
    re.IGNORECASE,
)
_CONTRADICTIONS = re.compile(r"\b(?:contradict\w*|conflicting notes?|changed my mind|change of mind|disagree\w*)\b|\b(?:conflicts?|disagreements?) (?:in|between|among|across) (?:my |the |these )?notes\b"
                             r"|\binconsistenc(?:y|ies)\b|^\W*(?:please )?(?:check|look|search|scan|go through)(?: (?:through|over) )?(?: (?:my|the) notes)? for (?:any )?(?:contradictions?|conflicts?|clashes)\b|\b(?:any (?:of )?(?:my |the )?notes?|(?:anything|something)\b[^?.]{0,30}\bnotes?)\b[^?.]{0,30}\b(?:inconsistent|contradictory|conflict(?:s|ing)?\b(?!\s+with\b(?!\s+(?:each|one|another|other))))", re.IGNORECASE)  # notes among themselves, never "conflicts with the dentist"
#: "What am I forgetting" is what is outstanding; "what have I forgotten" is the faded notes
#: (second eye F13d), which the older readers list as titles.
_FORGETTING = re.compile(
    r"\bwhat (?:am i|have i been|did i) forget\w*\b|\banything (?:i(?:'m| am)|i have) forgett\w+\b"
    r"|^(?:is there )?anything (?:i(?:'ve| have)? )?(?:forgot|forgotten|missed|overlooked)\b|\bdid i forget (?:anything|something)\b"
    #: "do I need to follow up on anything": the open loops, not a word match on a note about follow-up questions (L-chat-676).
    r"|\b(?:do i (?:need|have) to|should i|anything (?:i|to)(?: (?:need|have|ought) to)?|is there anything (?:i (?:need|have) )?to|what (?:do|should) i (?:need to )?)\s*follow(?:ing)? up(?: on| with)?\s*(?:anything|something|on anything)?\W*$",
    re.IGNORECASE,
)


def _moved_since(session: Session, now: datetime, subject: str, told: str) -> list[str]:
    """The days, prices and choices a later note changed, as the notes' own cards say them, less what `told` already says."""
    from tessellate.ai import moved_on, supersede
    from tessellate.api import library_offers

    no = set(library_offers.kept_back())
    held = [c for c in moved_on.ledger(session).changes if c.key not in no and supersede.about(subject, c.was.said, c.now.said)]
    return [moved_on.spoken(c, now.date()) for c in held if not (c.was.phrase and c.was.phrase.lower() in told)][-6:]


def _changes_of_mind(session: Session, now: datetime, question: str = "") -> str:
    """The insights reader's dated changes of mind (a plan left open is none: audit 1222 b1), then each subject a newer
    note replaced (`supersede.changes`, the pairing answers are read through), L-chat-8."""
    from tessellate.ai import insights, supersede

    subject = supersede.ask_subject(question)
    #: A named subject keeps only its own changes (L-chat-245): the words in the line or in either note.
    lines = [i.text for i in insights.from_session(session, now.date(), limit=12) if i.rule == "contrast" and supersede.about(subject, i.text)][:4]
    lines += [supersede.changes_line(r, now.date()) for r in supersede.changes(_notes(session)) if supersede.about(subject, str(r.older.get("content")), str(r.newer.get("content")))][-4:]
    lines += _moved_since(session, now, subject, " ".join(lines).lower())
    if not lines and subject:
        return f"I found no change of mind about {subject} in your dated notes."
    if not lines:
        return "I found no change of mind in your dated notes. Notes that say different things about the same subject on different days would show here."
    return "Each change of mind in your dated notes:\n\n" + "\n".join(f"- {line}" for line in lines)


#: A change asked for that no act parses ("please edit board item for me") is the model's tool to park, never a
#: records query for boards "about me" (tests/test_harness_l565.py).
_CHANGES = re.compile(r"^(?:please |pls |can you |could you )*(?:edit|delete|remove|rename|move|update|merge|archive|trash|restore|replace|overwrite|unlink|untag|tag (?:my|the|this|that))\b", re.I)


def _figures_first(session: Session, question: str, *, now: datetime, bare: str) -> list[dict] | None:
    """A number the person keeps ("dad's blood pressure", "my 5k times"), whose every word is its name or an asking word;
    then money's own words: a change over time, a month pivot, a total with its months (L-chat-628)."""
    return number_events(session, question, now=now) or money_events(session, question, now=now, bare=bare)


#: What a question over the tables is not: the notes' own words on a subject, which the composer reads and cites.
_OF_THE_WORDS = re.compile(r"\bwhat (?:do|does|did|have|has) .*\b(?:say|says|said|written|know|learn(?:ed|t)?)\b|\b(?:summari[sz]e|summary|sum up|recap|overview|explain|tell me (?:about|more)|everything (?:about|on|i|we|you|that)|remind me|draft|quiz|table|chart|graph|plot|csv|spreadsheet)\b", re.I)


def _an_act(question: str, now: datetime) -> bool:
    """An imperative is the act layer's ("make a mind map called X", "mark the passport reminder done"): a reader
    answering it lists what exists and does nothing. A find is a search, which the readers answer as rows."""
    from tessellate.ai import acts, starter_acts

    act = acts.parse(question, now)
    #: "Put it in today's note" is read by the starters alone, and listed what was written today.
    return act is not None and act.get("intent") != "find" or _CHANGES.match(question) is not None or (starter_acts.read(question) or ("",))[0] in starter_acts.WRITES


def _is_drawn(question: str) -> bool:
    """"Chart my runs by week", "draw a mind map of my garden notes": drawn (L-chat-414), not listed as rows."""
    from tessellate.ai import composer_mermaid

    return bool(composer_extra.drawn_asks(question) or composer_mermaid.asks(question))


def _share_events(session: Session, question: str, now: datetime) -> list[dict] | None:
    """A share of the whole, or one stretch against the same days of the last: the ask box counts it by the day."""
    from tessellate.ai import stats_ask, stats_say

    if not _SHARE.search(question):
        return None
    read, counted = stats_say.reply(question, session, now, week_first_day(deps.get_config()))
    return [{"type": "answer", "delta": counted.text, "records": True, "tabled": True}] if counted is not None and stats_ask.charted(read, question) else None


def _asked_before(history: list[dict] | None) -> list[str]:
    return [str(turn.get("question") or "") for turn in (history or [])[-6:]]


def _drawn_rows(session: Session, said: query_say.Said, result: dict, for_model: bool) -> list[dict]:
    if not for_model and not query_answer.on_cards(said):
        return []
    return chat_layout.records_events(session, result, "" if for_model else said.text)


def table_events(session: Session, question: str, history: list[dict] | None, now: datetime, *, for_model: bool = False, model_up: bool = False, note_open: bool = False, ask: bool = False) -> list[dict] | None:
    """A question any kind of thing the notebook keeps answers by its fields ("any notes with no tag", "the biggest file"),
    read, counted and said by the reader the Statistics page asks (`ai/query_answer`), model or none (L-chat-3660)."""
    if composer_suggest.open_ended(question):
        return None  # "find a note": which one is asked, and the reply names it
    #: With no model, a summary of one tag or category is every note in it (L-chat-7404), though the act layer reads
    #: "sum up" too; a model reads them itself.
    if not (for_model or model_up) and (summed := set_summary.said(question, session, now, lambda: _notes(session))):
        return [{"type": "answer", "delta": summed.text, "records": True, "tabled": True}, {**_cites_event([]), "next": summed.asks}]
    if _an_act(question, now) or _OF_THE_WORDS.search(question) or _is_drawn(question):
        return None
    try:
        #: A day, a price or a choice a later note changed, before a reader that would find the first one written or its reminder.
        if not note_open and (stands := chat_moved.events(session, question, now)) is not None:
            return stands
        if not for_model and not _of_the_days(question) and (share := _share_events(session, question, now)) is not None:
            return share
        return _read_off_the_tables(session, question, _asked_before(history), now, for_model=for_model, model_up=model_up, note_open=note_open, ask=ask)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the notebook's tables could not be read")
        return None


def _read_off_the_tables(session: Session, question: str, earlier: list[str], now: datetime, *, for_model: bool, model_up: bool, note_open: bool, ask: bool) -> list[dict] | None:
    if query_answer.by_its_place(question) or chat_table_gate.picks_from_the_composer(question, earlier, session, now):
        return None
    said, book = query_answer.answer(question, session, now, earlier), query_answer.query_kinds.book(session, now)
    if isinstance(said, query_answer.Unread) and chat_table_gate.says_what_is_missing(question, said):
        return [{"type": "answer", "delta": query_say.miss(said, book), "records": True}]
    if not isinstance(said, query_say.Said) or chat_table_gate.left_to_the_composer(said, question, ask=ask) or chat_table_gate.the_notes_say_more(said, book) or model_up and chat_table_gate.handed_to_the_model(said):
        return None
    if note_open and chat_table_gate.of_the_open_note(said, question):
        return None
    result = query_answer.result(said, book)
    rows = _drawn_rows(session, said, result, for_model)
    if for_model:
        return [{"type": "answer", "delta": said.text, "records": True, "result": result, "tabled": True}, *rows]
    asks = [{**_cites_event([]), "next": said.next}] if said.next else []
    text = "\n\n".join(filter(None, [said.text, composer_kinds.besides(session, question, now.date())]))
    return [{"type": "answer", "delta": text, "records": True, "result": result, "tabled": True}, *rows, *_drawn_bar(session, said, now), *asks]


def _drawn_bar(session: Session, said: query_say.Said, now: datetime) -> list[dict]:
    """Every category or tag listed comes with its bar, as `/categories` and `/tags` draw it."""
    plan = said.plan
    if plan.kind not in ("tag", "category") or plan.agg or plan.group or plan.conds or plan.limit:
        return []
    drawn = composer_talk.drawing(session, plan.kind, now.date())
    return [drawn] if drawn else []


#: The questions the counts by day answer better than a table does.
_SHARE = re.compile(r"\b(?:share|percent(?:age)?|proportion|fraction|compared (?:to|with)|versus|vs|than)\b|%", re.I)


def _of_the_days(question: str) -> bool:
    """A share of the days written on, which the table reader counts; the counts by day give only a total."""
    from tessellate.ai import query_read

    return " share days " in f" {query_read.plain(question)} "


def record_events(session: Session, question: str, *, now: datetime, bare: str = "", ask: bool = False, for_model: bool = False,
                  model_up: bool = False) -> list[dict] | None:
    """A question read as a query over the notebook's records ("the last 12 notes I wrote", "my decisions in December as
    a table"), answered as rows, model or none (L-chat-627, L-chat-631, decision 75); the event carries them as `result`
    (`composer_query.published`). `for_model`: the model's `read_records` call, so a table in its words still draws."""
    if _an_act(question, now):
        return None
    #: One board picked (lane P), what documents hold (lane NT), a quiz or deck "on my golf notes" (L-chat-758): no list.
    if composer_kinds.not_rows(question):
        return None
    if (figures := _figures_first(session, question, now=now, bare=bare)) is not None:
        return figures
    if for_model and (tabled := table_events(session, question, None, now, for_model=True)) is not None:
        return tabled
    if _is_drawn(question):
        return None
    engine = composer_extra.composer_query  # through composer_extra, the composer's front door (tests/test_composer_boundary.py)
    pool = None

    def notes() -> list[dict]:
        nonlocal pool
        pool = pool if pool is not None else _notes(session)
        return pool

    fetch = composer_extra.composer_records.Fetch(notes=notes, reminders=lambda: _reminders(session), goals=lambda: _goals(session), documents=lambda: _documents(session),
                                                  links=lambda: _links(session), boards=lambda: _boards(session), meaning=_near(session),
                                                  runs=lambda: run_query.rows(notes()))
    try:
        sources = composer_extra.composer_sources.SOURCES
        if run_query.owns(question, composer_extra.composer_records.parse(question, now.date(), sources), now):
            return None  # the run's own words answer it, model or none (`chat_service_retrieve._runs`, L-chat-629)
        res = engine.answer(question, now.date(), sources, fetch, ask=ask, model_up=model_up)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the records reader failed")
        return None
    if res is None or not res.text:
        return None
    result = engine.published(res)
    #: The notes it linked frame the next turn ("when did I write that", L-chat-635).
    from tessellate.ai import composer_dialogue

    frame = composer_dialogue.turn_frame(question, {"text": res.text}, pool or [], now.date())
    #: The same block the model's `read_records` call draws (L-chat-634), so the layout is the same model or none.
    return [{"type": "answer", "delta": res.text, "records": True, "result": result}, *chat_layout.records_events(session, result, "" if for_model else res.text),
            *([{"type": "frame", "frame": frame}] if frame else [])]


tool_records.use_reader(record_events)  # the model's `read_records` reads what this reads (L-chat-634)

#: An order to set a reminder is never a question about when the person writes ("buy milk after work").
_REMIND_ORDER = re.compile(r"^(?:(?:please|can you|could you|hey|ok|okay)\b[ ,]*)*(?:remind me\b|set (?:me )?(?:a |an )?(?:reminder|alarm)\b)", re.I)


def notebook_events(session: Session, question: str, *, now: datetime) -> list[dict] | None:
    """The answer to a question about the notebook's shape that rules can
    settle: the Patterns line ("what keeps coming up"), the dated changes of
    mind ("any contradictions"), what is overdue or open ("what am I
    forgetting"). With no model it is the answer; with one it is handed over
    as facts, so both paths say the same (second audit G11, parity)."""
    from tessellate.ai import composer_plan, insight_asks, insights

    text = " ".join((question or "").split())
    if _REMIND_ORDER.match(text):
        return None
    try:
        if _FORGETTING.search(text):
            pool = _notes(session)
            ctx = Ctx(question=text, notes=pool, now=now, reminders=_reminders(session), goals=_goals(session), older_open=_older_open(session, pool), open_more=_open_more(session), open_said=_open_said(session))
            reply = composer_plan._left(ctx)  # noqa: SLF001
            said = "" if reply and reply.empty and re.search(r"\bfollow(?:ing)? up\b", text, re.I) else reply.text if reply else ""  # nothing open on a follow up searches the notes (L-chat-1894)
        elif _CONTRADICTIONS.search(text):
            said = _changes_of_mind(session, now, text)
        elif (asked := insight_asks.answer(text, _notes(session), now.date())) is not None:
            said = asked
        elif _PATTERNS.search(text):
            found = insights.from_session(session, now.date(), limit=4)
            said = ("\n".join(f"- {line}" for line in insights.listed(found)) if found else
                    "Nothing repeats enough to call a pattern yet. A subject needs to turn up in several notes over a few weeks.")
        else:
            return None
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the notebook-shape reader failed")
        return None
    return [{"type": "answer", "delta": said}] if said else None


def starter_leads(session: Session, now: datetime) -> list[str]:
    """Starter chips that name something in the notebook: what is due this
    week first, then `composer_voice.suggested_searches` (the latest on the
    newest titled note, what is outstanding), in place of category names said
    as topics (second composer audit G12)."""
    from datetime import timedelta

    from tessellate.ai import composer_voice

    leads: list[str] = []
    try:
        week = now.date() + timedelta(days=7)
        if any(not r["done"] and r["due_at"] is not None and now.date() <= r["due_at"].date() <= week for r in _reminders(session)):
            leads.append("What's due this week?")
        leads += [str(s["query"]) for s in composer_voice.suggested_searches(_notes(session), today=now.date(), limit=2)]
    except Exception:  # noqa: BLE001  # the category chips stand in
        log.exception("chat: the starter leads failed")
    return leads


def kinds_events(session: Session, typed: str, now: datetime, *, finds: bool = True) -> list[dict] | None:
    """A kind that is not notes listed, picked or found, with a model up: the reader the no-model turn reads
    in `_early_events` (decision 75, lane P)."""
    if act_registry.cued_tool(typed) == "find_on_screen":
        return None  # the tool's, not a find of saved views (L-chat-990)
    try:
        #: The tables, pictures and checklists inside notes first ("show me my tables"), then the kinds' own.
        found = (composer_kinds.composer_items.answer(session, typed) or composer_kinds.listed(session, typed, now, _titled(typed), finds=finds)
                 or composer_kinds.composer_kind_asks.events(session, typed, now))
    except Exception:  # noqa: BLE001  # a reader's failure leaves the question to the model
        log.exception("chat: the kinds reader failed")
        return None
    #: Said word for word, as the records are (`chat_turn._facts_turn`): the links are the answer.
    return [{**e, "records": True} if e.get("type") == "answer" else e for e in found] if found else None


def _early_events(session: Session, typed: str, history: list[dict], now: datetime, *, note_open: bool = False, voice: str = "natural",
                  bare: str = "", ask: bool = False, as_of: bool = False) -> list[dict] | None:
    """The readers that go before any note is read. Each reads what was typed, not the rewritten
    question: a follow-on rewrites that ("no cancel it" became a question about a note)."""
    #: "show me where the graph view is on screen" names the tool that takes the person there, not a find
    #: of saved graph views, which answered it before any model was asked (L-chat-990).
    if act_registry.cued_tool(typed) == "find_on_screen":
        return None
    #: "cancel" while a card waits drops that card (CHAT_PLAN X17); the card waiting is not a topic.
    if (dropped := composer_cancel.reply(typed, history)) is not None:
        return dropped
    if (undone := composer_cancel.undo_reply(session, typed, history)) is not None:
        return undone
    if (nothing := composer_cancel.nothing_reply(typed, history)) is not None:
        return nothing
    if not as_of and (tabled := table_events(session, typed, history, now, note_open=note_open, ask=ask)) is not None:
        return tabled
    #: An edit history, a non-note kind found or counted, advice, a note's sum (L-chat-382 to 388), before the
    #: records reader: its sources read one kind at a time and would count maps as boards or miss a search.
    if (kinds := composer_kinds.events(session, typed, now, _titled(typed))) is not None:
        return kinds
    if (decided := record_events(session, typed, now=now, bare=bare, ask=ask)) is not None:
        return decided
    #: A kind and a subject the records reader has no table for: "any targets to do with running" (L-chat-2880).
    if (found := composer_kinds.composer_kind_asks.events(session, typed, now)) is not None:
        return found
    if (changed := composer_thennow.answer(session, typed)) is not None:
        return [{"type": "answer", "delta": changed}]
    #: A follow-on that reads the turn before ("any other diagrams", "what are those tags", INBOX 1729 b).
    if (talked := composer_talk.reply(session, typed, history, now.date(), voice=voice)) is not None:
        return talked
    #: With a note open, "what am I forgetting" is that note's own list (L228), not the notebook's.
    if note_open and _FORGETTING.search(typed):
        return None
    return notebook_events(session, typed, now=now)


def aged_reply(session: Session, question: str, history: list[dict], now: datetime, linked: bool = True) -> str | None:
    """The oldest or newest of what is still to do (`ai/aged_tasks`)."""
    from tessellate.ai import aged_tasks

    want = aged_tasks.of_the_talk(question, [str(turn.get("question") or "") for turn in (history or [])[-6:]])
    return aged_tasks.answer(want, session, now, linked) if want else None


def events(session: Session, question: str, history: list[dict], *, now: datetime, seed: str, open_ids: list[int],
           follow_kind: str = "", said: str = "", asked: str = "", ask: bool = False, voice: str = "natural", bare: str = "", as_of: bool = False) -> list[dict] | None:
    """The answer events for a question this module reads, else None. A
    failure is logged and leaves the question to the older readers."""
    if said_first := aged_reply(session, asked or question, history, now):
        return [{"type": "answer", "delta": said_first}]
    if (early := _early_events(session, asked or question, history, now, note_open=bool(open_ids), voice=voice, bare=bare, ask=ask, as_of=as_of)) is not None:
        return early
    parsed, opened = _to_open(session, asked or question)
    if any(item["kind"] != "note" for item in opened):
        return None  # the open act's own (ai/open_acts.py): a button per thing, not the composer's note links
    if _summary_goes_elsewhere(session, question):
        return None
    if (read := read_events(session, asked or question, model=deps.get_ollama().is_running())) is not None:
        return read
    pool = _notes(session)
    ctx = Ctx(question=question, notes=pool, now=now, history=history, seed=seed, open_ids=open_ids, older_open=_older_open(session, pool), open_more=_open_more(session), open_said=_open_said(session),
              follow_kind=follow_kind, said=said, asked=asked or question, ask=ask, reminders=_reminders(session), goals=_goals(session), voice=voice,
              documents_made=_documents_made(session), documents_of=_documents_of(session), documents_read=_documents_read(session))
    said = _extra_events(ctx)
    if said and opened:
        #: Only notes matched: the composer's own answer and link stay (the ranker's defining note, the follow-ons
        #: that read it), and the open act's buttons ride under it (reply-kit.js `replyOpenPanel`).
        from tessellate.ai import open_acts

        said = [*said, open_acts.panel(parsed, opened)]
    return said


def _told_rows(session: Session, probes: tuple[str, ...], only: set[int] | None = None) -> list[dict]:
    """The notes in sight holding one of `probes` (of `only`, when given): no draft, archived, private or binned one. Inside
    an open private space its own sealed notes too, which hold no probe until read."""
    kept = [Entry.is_draft.is_(False), Entry.archived_at.is_(None), *([] if only is None else [Entry.id.in_(only)])]
    found = chat_pool_repo.notes_holding(session, _visible(*kept), probes)
    if here := private_space.sealed_here(session):
        sealed = chat_pool_repo.notes_holding(session, (*here, *kept))
        found += [(i, manager_text.readable(text), *rest) for i, text, *rest in sealed]
    return [{"id": i, "content": text, "created_at": _wall(made), "edited_at": _wall(changed), "brought": brought} for i, text, made, changed, brought in found if made]


def _never(session: Session, ask: told_when.Ask, older: str, cited: set[int], today: date) -> tuple[str, list[dict]] | None:
    """An older answer that gives a day to a thing no note tells as done, or to somebody else's, is replaced. The notes it
    cites are read first; the whole notebook only when those give it nothing, so no note of one's own is passed over.
    No words: another note may tell it, so the older answer goes and the notebook is read."""
    if not (cited and told_days.dated(older)):
        return None
    probes = told_when.probes(ask)
    if not told_when.never_told(ask, _told_rows(session, probes, cited)):
        return None
    if not (found := told_when.never_told(ask, _told_rows(session, probes))):
        return "", []
    note, theirs = found
    return (told_days.of_another if theirs else told_days.not_done)(note, today)


def _stands(session: Session, ask: told_when.Ask, older: str, cited: set[int]) -> bool:
    """Whether an older answer is kept, decided before the notebook is read: it is dated and a note it cites tells it as
    done. "The last time" may be newer than what it cites."""
    if ask.last or not told_days.dated(older):
        return False
    rows = _told_rows(session, told_when.probes(ask), cited)
    return any(t is not None and t.level == told_days.TELLS for t in (told_when.told(ask, r) for r in rows))


def _told(session: Session, ask: told_when.Ask, since: date | None, until: date | None, now: datetime, older: str = "") -> tuple[str, list[dict]] | None:
    """`older`: another reader's answer. Where that says when, only a note that tells it as done can change it."""
    rows = _told_rows(session, told_when.probes(ask))
    asks = [ask, *told_when.also_called(ask, rows)]
    if len(asks) > 1:
        rows = _told_rows(session, tuple(p for a in asks for p in told_when.probes(a)))
    if told_days.dated(older) and not told_when.could_tell(ask, rows):
        return None
    #: "When did I miss the bus last week": the notes of that week, or all of them when it has none.
    of_then = [r for r in rows if (since or date.min) <= r["created_at"].date() <= (until or date.max)]
    return told_when.answer(asks, of_then or rows, now)


def _instead(
    session: Session, ask: told_when.Ask, since: date | None, until: date | None, now: datetime, instead_of: tuple[str, set[int]] | None,
) -> tuple[tuple[str, list[dict]] | None, tuple[str, set[int]] | None]:
    """What the notes say, and the older answer it must add something to; None for that where the older one gave
    somebody else's day or one of a thing not done, which is replaced outright."""
    older, cited = instead_of or ("", set())
    if never := _never(session, ask, older, cited, now.date()):
        return (never, None) if never[0] else (_told(session, ask, since, until, now), None)
    if _stands(session, ask, older, cited):
        return None, None
    return _told(session, ask, since, until, now, older), instead_of


def of_another_unsaid(session: Session, question: str) -> str:
    """"Did my sister have surgery" over a note of the writer's own surgery: no note says it of them (`ai/of_whom.py`)."""
    if (found := of_whom.asked(question)) is None:
        return ""
    who, ask = found
    #: The notes of the thing, and those of the person, which may give their name ("Mel is my sister").
    return of_whom.unsaid(who, ask, _told_rows(session, (*told_when.probes(ask), who.split()[-1].lower())))


def told_when_events(session: Session, question: str, now: datetime, as_of: bool = False, instead_of: tuple[str, set[int]] | None = None) -> list[dict] | None:
    """"When did we move house", "how long have I had the dog": what the notes say on it, quoted, each with the day the
    note was written (`ai/told_when.py`). None when it is another reader's, or when the answer it would stand
    `instead_of`, with the notes that cites, already says when."""
    asked = understand(question, now)
    if as_of:
        return None
    if (ask := told_when.read(undated(question, asked) or question)) is None:
        return _not_begun(session, question, now, instead_of)
    if ask.unit and instead_of and ask.unit[:-1] not in instead_of[0]:
        instead_of = "", set()  # "how many months" is not answered by a date
    try:
        said, stands = _instead(session, ask, asked.since, asked.until, now, instead_of)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the notes could not be read for when a thing was")
        return None
    if not said or not said[0]:
        return None
    telling = {r["note_id"] for r in said[1] if r.pop("tells", False)}
    if stands and not told_days.leaves_open(*stands, telling):
        return None
    frame = {"note_ids": [r["note_id"] for r in said[1]], "subject": told_when.subject(ask, question), "ask": question, "person": "", "dates": [], "window": [], "items": []}
    return [{"type": "answer", "delta": said[0]}, _cites_event(said[1]), {"type": "frame", "frame": frame}]


def _not_begun(session: Session, question: str, now: datetime, instead_of: tuple[str, set[int]] | None) -> list[dict] | None:
    """"How long have I been running" answered by "Haven't started running yet" says it has not begun."""
    if not (instead_of and (ask := told_when.habit(question))):
        return None
    said = _never(session, ask, *instead_of, now.date())
    return [{"type": "answer", "delta": said[0]}, _cites_event(said[1])] if said and said[0] else None


def _titled(text: str) -> bool:
    """"Find the document Test Document", "find the Kitchen plan board": a kind and a title, which the open act
    answers (`open_acts`, with its own "I found no document called" line); "find the board about Harbor" is a search."""
    from tessellate.ai import open_acts

    opened = open_acts.read(" ".join(str(text or "").replace("?", " ").split()))
    return bool(opened and opened["kind"] and not re.match(r"(?:about|with|that|which|containing|mentioning|on|for|where)\b", opened["name"], re.I))


def _to_open(session: Session, typed: str) -> tuple[dict | None, list[dict]]:
    """How "open Test Document" was read and the things it names (a document, board, map or a note by its
    title), for the open act."""
    from tessellate.ai import open_acts

    parsed = open_acts.read(typed)
    return parsed, ((open_acts.plan(session, parsed).get("open") or []) if parsed else [])


def open_events(session: Session, typed: str) -> list[dict] | None:
    """The open act said and done, model or none (decision 75, L-chat-313): "Open “Cloud plan”" names one
    thing, so the line and its button come back and the page opens it. None when nothing is named."""
    from tessellate.ai import open_acts

    parsed, opened = _to_open(session, typed)
    if not opened:
        return None
    return [{"type": "answer", "delta": open_acts.plan(session, parsed)["line"]}, open_acts.panel(parsed, opened)]


def _summary_goes_elsewhere(session: Session, question: str) -> bool:
    """"Summarise this" and "summarise Travel" read the open note or a whole
    category, which the digest does better than a title match; "summarise my
    week" is the week's recap (`ai/activity`), not a note's summary."""
    return bool(
        composer_digest_sentences.about_this(question)
        or composer_digest_sentences.named_category(question, categories_repo.names(session))
        or activity.as_recap(question) != question
    )


def _extra_events(ctx: Ctx) -> list[dict] | None:
    try:
        reply = composer_extra.answer(ctx)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the study, plan or calc reader failed")
        return None
    return None if reply is None else _reply_events(reply)


def worked_events(session: Session, question: str, now: datetime) -> list[dict] | None:
    """A price against a limit the notes state, worked out by the app, model or none (L-chat-953)."""
    reply = composer_extra.worked(Ctx(question=question, notes=_notes(session), now=now)) if composer_extra.asks_worked(question) else None
    return None if reply is None else _reply_events(reply)


def _reply_events(reply: Reply) -> list[dict]:
    out: list[dict] = [{"type": "answer", "delta": reply.text}]
    if reply.offer:
        out.append({"type": "offer", "offer": reply.offer})
    if reply.asks:  # a deck saves as a note and offers its study run (L-chat-287)
        out.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": reply.asks}})
    if card := forms.build(getattr(reply, "form", None)):
        out.append(forms.event(card))
    if getattr(reply, "study", None):
        out.append({"type": "study", "study": reply.study})
    if getattr(reply, "cites", None):
        out.append(_cites_event(reply.cites))
    return out


def _cites_event(rows: list[dict]) -> dict:
    """The notes a listed answer found, as its grounding: the "Cites N notes" button under it (L-chat-372).
    `exact`: the rows are the notes the reader listed, not sentences matched after the fact."""
    from tessellate.ai import grounding

    return {"type": "grounding", "sentences": rows, "next": [], "support": grounding.composed_support(None, rows), "exact": True}


def reminder_events(session: Session, question: str, *, now: datetime) -> list[dict] | None:
    """The reminders' answer to `question` ("did I pay the phone bill"), or None: the answer with no
    model (`composer_extra`), facts with one, so both paths read the same reminders (audit 2 G3 parity)."""
    from tessellate.ai import composer_plan, utilities

    text = " ".join((question or "").split())
    if utilities.kind_of(text) == "generate":
        return None  # "write me a study plan" is the model's to write, from the notes it is given (L-chat-948)
    try:
        #: The notes ride in the first context too: "when is Jess's party" is the reminder and the note's own
        #: sentence, the same two paragraphs with a model up and off (L-chat-760).
        notes = _notes(session)
        ctx = Ctx(question=text, notes=notes, now=now, reminders=_reminders(session))
        reply = composer_extra.when(ctx, text)
        if reply is None:
            #: "what's on today": the agenda the composer lays out, the notes' dates and the reminders together.
            reply = composer_plan.answer(Ctx(question=text, notes=notes, now=now, reminders=ctx.reminders, goals=_goals(session)))
    except Exception:  # noqa: BLE001  # the model answers as before
        log.exception("chat: the reminder reader failed")
        return None
    if not reply:
        return notebook_events(session, text, now=now)
    return [{"type": "answer", "delta": reply.text}]


def hello_events(session: Session, question: str, *, now: datetime, voice: str = "natural", persona: tuple[str, ...] = ()) -> list[dict] | None:
    """The facts of a hello (the streak, the last note, the reminders due), so
    a model that answers "good morning" writes from the same numbers the
    composed welcome says (parity, decision 75). None for any other turn."""
    from tessellate.ai import composer_remark, composer_smalltalk

    #: A hello that leads a request is the request's turn, not a hello (review of 1749).
    if composer_smalltalk.social_kind(question) not in ("greeting", "morning") or not composer_remark.bare_hello(question):
        return None
    if composer_remark.register(question) == "casual":
        #: A tapped hello is answered in a line, in the composer voice, for the model too (INBOX 1749, parity).
        return [{"type": "answer", "delta": persona_talk(question, persona, [], "") or composer_remark.casual_hello(question, voice)}]
    try:
        line = welcome_line(session, now, question=question)
    except Exception:  # noqa: BLE001  # the model greets as before
        log.exception("chat: the welcome facts failed")
        return None
    return [{"type": "answer", "delta": line}] if line else None


def remark_facts(session: Session, question: str) -> str:
    """What a model is told about a remark: that it is one, and the one note that bears on it."""
    from tessellate.ai import composer_remark

    return composer_remark.facts(question, lambda word: note_bearing(session, word))


def facts_events(session: Session, question: str, *, now: datetime, chat: bool = True, voice: str = "natural", persona: tuple[str, ...] = ()) -> list[dict] | None:
    """What the app knows that a model is handed as facts: the reminders'
    answer, the agenda, a hello's numbers (Chat only: the Ask box answers a hello with its hint), or one of the reads the agent has a
    tool for (`ai/parity_reads`)."""
    return reminder_events(session, question, now=now) or goal_events(session, question, now=now) or topic_events(session, question) or (hello_events(session, question, now=now, voice=voice, persona=persona) if chat else None) or read_events(session, question, model=True)


def goal_events(session: Session, question: str, *, now: datetime) -> list[dict] | None:
    """What the Goals table (or the Diagrams store) answers to `question` ("what goals do I have",
    "what's left on X", "what diagrams do I have"), as an answer event, or None: the composer's answer
    with no model, the model's facts with one (decision 75 parity)."""
    try:  # through composer_extra, the composer's front door for these asks (tests/test_composer_boundary.py)
        ctx = Ctx(question=" ".join((question or "").split()), notes=[], now=now, goals=_goals(session), documents_of=_documents_of(session))
        #: A kind noun reads its store either way (L-chat-339): goals and lists, then diagrams.
        reply = composer_extra.composer_goals.answer(ctx) or composer_extra.composer_diagrams.answer(ctx)
    except Exception:  # noqa: BLE001  # the model answers as before
        log.exception("chat: the goals reader failed")
        return None
    return [{"type": "answer", "delta": reply.text}] if reply else None


def item_cards(session: Session, grounding: list[dict] | None, question: str | None, answer: str, sent: set) -> list[dict]:
    """The cards for the tables, pictures, files and checklists an answer cites, model or composer alike
    (decision 75): the items of a kind the question names, or the ones the answer quotes. None under a panel."""
    if "panel" in sent or not answer or not grounding:
        return []
    try:
        found = composer_kinds.composer_items.cited(session, [row.get("note_id") for row in grounding], question or "", answer)
    except Exception:  # noqa: BLE001  # the answer stands without its cards
        log.exception("chat: the item cards failed")
        return []
    return [found] if found else []


def open_item_events(session: Session, question: str, *, now: datetime) -> list[dict] | None:
    """What is still to do about a name ("what do I still need for the seed library"): its page's own open items, the
    same with a model or none (decision 75). A goal of that name has steps of its own and answers first."""
    try:
        reply = room_ask.answer(session, question, now)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the open items reader failed")
        return None
    return None if reply is None or goal_events(session, question, now=now) else _reply_events(reply)


def topic_events(session: Session, question: str) -> list[dict] | None:
    """The graph's topics read ("topics?", "notes in the glaze topic", lane Q) as an answer event, or None:
    the composer's answer with no model, the model's facts with one (decision 75 parity)."""
    said = " ".join((question or "").split())
    if not composer_extra.composer_topics.asks(said):
        return None
    try:
        from tessellate.entry import graph_topics
        from tessellate.entry.manager_text import plain_label

        topics = graph_topics.topics_now(session)
        ids = {int(i) for t in topics for i in t.get("ids", [])}
        rows = notes_repo.by_ids(session, ids) if ids else []
        titles = {e.id: plain_label(e.content, 80) for e in rows if not e.is_private and not e.is_deleted}
        reply = composer_extra.composer_topics.answer(said, topics, titles)
    except Exception:  # noqa: BLE001  # the model answers as before
        log.exception("chat: the topics reader failed")
        return None
    return [{"type": "answer", "delta": reply}] if reply else None


def number_events(session: Session, question: str, *, now: datetime) -> list[dict] | None:
    """A number written down again and again, answered from its readings with its chart (`ai/kept_numbers_ask.py`), or None."""
    from tessellate.ai import kept_numbers_store

    try:
        got = kept_numbers_store.answer(session, question, now)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the kept numbers reader failed")
        return None
    if got is None:
        return None
    drawn = [{"type": "chart", "chart": got.chart}] if got.chart else []
    return [{"type": "answer", "delta": got.text}, *drawn, _cites_event(got.rows)]


def money_events(session: Session, question: str, *, now: datetime, bare: str = "") -> list[dict] | None:
    """The money in the notes queried as rows ("groceries by month", "biggest expense in November", L-chat-628),
    as an answer event, or None: the composer's answer with no model, the model's facts with one (decision 75)."""
    try:  # through composer_extra, the composer's front door (tests/test_composer_boundary.py)
        reply = composer_extra.composer_money_rows.answer(" ".join((question or "").split()), _notes(session), now, number=bare == "count")
    except Exception:  # noqa: BLE001  # the model answers as before
        log.exception("chat: the money reader failed")
        return None
    return [{"type": "answer", "delta": reply}] if reply else None


def read_events(session: Session, question: str, *, model: bool = False) -> list[dict] | None:
    """The bin, earlier chats or the export hand-off, said once for the
    composer and, with a model up, handed over as facts (`ai/parity_reads`)."""
    from tessellate.ai import parity_reads
    from tessellate.api import meeting_brief

    try:
        found = meeting_brief.answer(session, question) or parity_reads.answer(session, question, model=model)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: a parity read failed")
        return None
    if found is None:
        return None
    return [{"type": "answer", "delta": found}]


def name_events(session: Session, question: str) -> list[dict] | None:
    """"what's my name", "who am I": answered from the profile, with a model up
    or not (G7; the name is local data, so the profile switch does not gate it)."""
    from tessellate.ai import address, personal
    from tessellate.core import deps

    kind = address.asks(question)
    if kind is None:
        return None
    line = address.answer(address.name_of(deps.get_config()))
    if kind == "who":
        own = personal.answer(question, lambda: personal.notes_of(session))
        if own and own.get("grounding"):
            line = f"{line}\n\n{own['text']}"
    return [{"type": "answer", "delta": line}]


def figures_events(session: Session, typed: str, history: list[dict], today, open_ids: tuple = ()) -> list[dict] | None:  # noqa: ANN001  # a date
    """A comparison, count or sum over the figures the last answers showed (`ai/composer_figures`, F6),
    or the links of the note "it" is (`ai/composer_openlinks`, F13 j)."""
    from tessellate.ai import composer_aliases, composer_checklist, composer_figures, composer_openlinks
    from tessellate.api import chat_people

    try:
        with composer_aliases.called(chat_people.groups(session, [])):  # a birthday goes under its person's own name
            said = composer_figures.answer(session, typed, history, today) or composer_openlinks.answer(session, typed, history, list(open_ids)) or composer_checklist.finished(session, typed)
    except Exception:  # noqa: BLE001  # the ordinary readers answer
        log.exception("chat: the figures reader failed")
        return None
    return [{"type": "answer", "delta": said}] if said else None


def note_bearing(session: Session, topic: str) -> tuple[int, str] | None:
    """`(id, title)` of the newest note that names `topic` as a word (or its
    stem: "run" finds "running"), for the one gentle link under a remark
    (INBOX 1749); None when no note does. Archived notes and drafts do not count."""
    from tessellate.ai import study

    from tessellate.ai import composer_remark

    if not (pattern := composer_remark.topic_pattern(topic)):
        return None
    word = re.compile(pattern, re.I)
    for n in _notes(session):
        if not n["archived"] and not n["draft"] and word.search(n["content"]):
            return n["id"], realise.cut_title(study.title_of(n["content"]), 60)
    return None


def only_chat(question: str) -> bool:
    """A hello, thanks, "how are you" or goodbye: nothing was read or handed over, so no Why trail."""
    from tessellate.ai import composer_smalltalk, persona_smalltalk

    return composer_smalltalk.social_kind(question or "") in persona_smalltalk.KINDS


def _hello_or_aside(typed: str, voice: str, recent: list[str], seed: str, history: list[dict], persona: tuple[str, ...]) -> list[dict] | None:
    """A tapped hello, with a persona's starter asks as the next chips; or a
    persona's own "how are you", "thanks" or "bye" line (the owner 2026-12-13).
    A written hello is not here: it keeps the day's facts (`_hello_reply`)."""
    from tessellate.ai import composer_smalltalk, intent, persona_smalltalk

    if hello := casual_greeting(typed, voice, recent, seed, history, persona):
        asks = persona_smalltalk.asks(persona, seed)
        return [{"type": "answer", "delta": hello}, *([{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}}] if asks else [])]
    aside = persona and intent.classify(typed) == intent.SMALLTALK and composer_smalltalk.social_kind(typed) in ("thanks", "how", "bye")
    own = persona_talk(typed, persona, recent, seed) if aside else ""
    return [{"type": "answer", "delta": own}] if own else None


def _with_sources(session: Session, history: list[dict]) -> list[dict]:
    """`history` with the notes each answer's frame names, by title, so "where did you get that" can say the note an
    answer quoted without naming it. The ids are client input: only notes that can still be read are named."""
    from tessellate.repo import visible_notes

    out = list(history)
    for i, turn in list(enumerate(history))[-3:]:
        ids = ((turn or {}).get("frame") or {}).get("note_ids") or []
        titles = {row.id: _turn_label(row.content) for row in visible_notes.by_ids(session, ids)} if ids else {}
        out[i] = {**turn, "sources": [titles[n] for n in ids if titles.get(n)]} if titles else turn
    return out


def talk_events(session: Session, typed: str, history: list[dict], seed: str, question: str, voice: str = "natural", persona: tuple[str, ...] = ()) -> list[dict] | None:
    """The turn when it is about the talk itself (`ai/composer_chat`: a feeling,
    "shorter", "which is higher") or about Atlas ("do you have feelings"), read
    on what was typed since a follow-on rewrites `question`. A feeling or a
    missed name offers the notes on its subject only when some are found."""
    from tessellate.ai import composer_chat, composer_remark, personal, phrasing

    if (named := name_events(session, question)) is not None:
        return named
    recent = [str(t.get("answer") or "") for t in history][-phrasing.RECENT :]
    if (hello := _hello_or_aside(typed, voice, recent, seed, history, persona)) is not None:
        return hello
    said = composer_chat.reply(typed, _with_sources(session, history), seed)
    if said is None and (remark := composer_remark.reply(typed, history, seed, voice)) is not None:
        #: A remark gets a human line and, when a note clearly bears on it, one link (INBOX 1749).
        said = composer_remark.with_link(remark[0], remark[1], lambda word: note_bearing(session, word), seed, voice)
    if said is None:
        itself = personal.about_me(question)
        return [{"type": "answer", "delta": itself}] if itself else None
    out: list[dict] = [{"type": "answer", "delta": said}]
    subject = composer_chat.feeling_subject(typed)
    #: A note must name the subject itself: the search also reads related words, and "visa" is not the Passport note.
    if subject and note_bearing(session, subject.split()[-1]) and mentioning(session, subject.split()[-1]):
        out.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [f"What do my notes say about {subject}?"]}})
    return out


def welcome_line(session: Session, now: datetime, *, question: str = "", voice: str = "natural", seed: str = "", said: list[str] | None = None, link: bool = False, bare: bool = False) -> str:
    """The composed welcome (CHAT_PLAN 1353): the time of day, the reminders
    due today, the title of the last note and the writing streak, built by the
    composition layer in the person's voice. A failure to count anything
    leaves that clause out; it never fails the greeting."""
    from tessellate.ai import composer_compose, due_summary, greeting_compose, study

    #: The dashboard counts neither a draft nor an archived note as a note, so
    #: neither is "the last note" here (audit 1028 S11).
    notes = [n for n in _notes(session) if not n["archived"] and not n["draft"]][:1]
    try:
        facts = greeting_compose.gather(session, now)
        total = facts.total
    except Exception:  # noqa: BLE001  # the clause is left out
        log.exception("welcome: the notebook's numbers failed")
        facts = greeting_compose.NotebookFacts()
        total = len(notes)
    #: The count is `due_summary`'s: today's and the overdue are said apart, as the dashboard says them.
    counted = due_summary.of(_reminders(session), now.replace(tzinfo=None))
    last = study.title_of(notes[0]["content"]) if notes else ""
    mood = composer_compose.mood_of(question, voice=voice, seed=seed, said=said or [], intent="welcome")
    #: In Chat the last note is a link the client opens (INBOX 1485: "didnt
    #: reference the note and no link or source was shown?").
    href = f"#/notes/{notes[0]['id']}" if link and notes else ""
    return composer_compose.welcome(mood, hour=now.hour, due=counted.today, overdue=counted.overdue, last=realise.cut_title(last, 60), streak=facts.streak, notes=total, question=question, last_href=href, bare=bare)


def language_events(session: Session, language: str, *, web_on: bool) -> list[dict]:
    """The notes in a language the person named ("japanese note", INBOX 1490):
    found by script or everyday words (`ai/note_language.py`), listed with
    their links, never a web search. None found says so and, with web search
    on, offers the web as a chip."""
    from tessellate.ai import composer_compose, note_language, tool_say

    found = [n for n in _notes(session) if not n["archived"] and not n["draft"] and note_language.is_in(n["content"], language)]
    label = note_language.label(language)
    if not found:
        events: list[dict] = [{"type": "answer", "delta": composer_compose.said_plain("none_language", language, label=label)}]
        if web_on:
            events.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [f"Search the web for {language}"]}})
        return events
    lead, body, chips = tool_say._found_notes(f"I found {realise.count_noun(len(found), 'note')} in {label}.", [{"id": n["id"], "content": n["content"]} for n in found], len(found), "")  # noqa: SLF001
    return [{"type": "answer", "delta": "\n\n".join(part for part in (lead, body, chips) if part)}]


_JOKE_FILED = frozenset({"joke", "jokes", "funny", "humour", "humor"})


def saved_joke(session: Session, seed: str = "") -> tuple[int, str] | None:
    """`(note id, its text)` of a note the person filed as a joke, by tag or by
    category (#jokes, Fun, Humour), newest first and the next one for each
    `seed`; None when there is none: "tell me a joke" is answered from them
    before the app owns up to having none (audit 1031 C46)."""
    from tessellate.entry import manager

    found = []
    for entry in chat_pool_repo.newest_notes(session, tuple(_visible()), 500):
        filed = {t.lower() for t in manager.shown_tags(entry)} | {str(manager.category_name_for(session, entry) or "").lower()}
        if filed & _JOKE_FILED or "fun" in filed:
            found.append(entry)
    if not found:
        return None
    entry = found[sum(map(ord, seed)) % len(found)]
    return entry.id, str(entry.content or "").strip()


def mentioning(session: Session, word: str) -> int:
    """How many notes the notes search finds for `word` ("test" finds
    "testing"), for a ping's one line (INBOX 1485). The search the listing
    runs (`search_notes`), so the count offered, the list shown and the answer
    given are one number (INBOX 1487); 0 when unreadable."""
    from tessellate.ai import tool_say
    from tessellate.ai import tools as agent_tools

    if not word.isalpha():
        return 0
    try:
        return tool_say.matched(agent_tools.execute_tool(session, "search_notes", {"query": word}))
    except Exception:  # noqa: BLE001  # no index yet: nothing is counted
        log.exception("chat: counting the notes a ping names failed")
        return 0


def _turn_label(content: str) -> str:
    """(Lives here, not in chat_turn: slot_reply reads it and chat_turn imports this
    module, so the other way round was an import cycle, CodeQL 1998.)
    A note as a history turn names it (`chatTurnObjects` in chat-attach.js):
    its first line without heading or list marks, up to the first stop."""
    first = re.sub(r"^[#*>\-\s]+", "", first_line.of(content))
    return re.split(r"[:.!?]", first)[0].strip()[:80]


def notes_instead(history: list[dict]) -> str:
    """The question the "Search my notes instead" chip was offered under: the
    last turn's, or "" when there is none (L217)."""
    return str(history[-1].get("question") or "").strip() if history else ""


def slot_reply(session: Session, question: str, history: list[dict]) -> str:
    """The reply to "Which note do you want pinned?" completes that act before anything
    routes it ("erm, the interesting bean one" is "Pin note 3"; INBOX 1570). The
    question itself when the last answer was not asking for a note."""
    if question.strip() == composer_web.NOTES_INSTEAD:
        return notes_instead(history) or question
    if picked := which_one.fill(question, composer_suggest.reference(question), history):
        return picked  # "Which note about “harbor”: ...?", answered
    if not composer_suggest.pending_kind(history):
        return question
    #: The notes the other readers here read (`_notes`: visible, newest 400), not a query of its own.
    return composer_suggest.fill_slot(question, history, [(n["id"], _turn_label(n["content"])) for n in _notes(session)]) or question
