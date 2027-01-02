"""The Guide's box (ROADMAP.md item 40): questions about the app from its own help,
which never touches the database (`ai/help_chat.py`), and anything else by Chat's
own turn (`api/onebox_guide.py`, L-general-3110)."""

from __future__ import annotations

import hashlib
import json
import logging

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from tessellate.ai import chat_directives, help_chat, meaning
from tessellate.ai.provider import ProviderError
from tessellate.api import chat_held, onebox_guide, typed_line
from tessellate.api.chat_agent import stop_when_gone
from tessellate.api.chat_request import TurnFrame, Used
from tessellate.core import activity, deps, shortcut_keys
from tessellate.core.deps import get_session
from tessellate.entry import manager, sample_notebook

router = APIRouter(prefix="/help", tags=["help"])


class HistoryTurn(BaseModel):
    role: str
    content: str = Field(max_length=help_chat.MAX_HISTORY_TURN_CHARS)
    #: The conversation's held directives after an answer, echoed back (`api/chat_held.py`).
    held: chat_held.HeldList = Field(default=None, max_length=chat_directives.MAX_HELD)
    #: What an answer drew on and what it was about, echoed back so a follow-on keeps to it (`api/onebox.py`).
    used: Used | None = None
    frame: TurnFrame | None = None


class AskBody(BaseModel):
    question: str = Field(min_length=1, max_length=help_chat.MAX_MESSAGE_CHARS)
    # Held by the client only (sessionStorage/module state): see
    # `ai/help_chat.py`'s docstring for why nothing here persists it.
    history: list[HistoryTurn] = Field(default_factory=list, max_length=help_chat.MAX_HISTORY_TURNS)

    #: **The window, applied here rather than refused** (INBOX 410). The panel
    #: sends its whole transcript (`helpChatHistory` in settings.js is never
    #: trimmed), and `max_length` on its own refused the fifth question of
    #: every conversation with a 422. The prompt only ever used the last
    #: `MAX_HISTORY_TURNS` turns, so keeping those is the same answer the model
    #: would have given, and the bound above still holds for what is kept.
    @field_validator("history", mode="before")
    @classmethod
    def _keep_the_window(cls, value):
        if isinstance(value, list):
            return value[-help_chat.MAX_HISTORY_TURNS :]
        return value
    #: Which surface the question was asked from, and that surface's own help
    #: copy. Both optional: the Guide is reachable from the header on every tab
    #: now (INBOX 190), and a question asked with something on screen is nearly
    #: always about that thing. `tab` is a short name from a fixed set
    #: (`help_chat.TAB_TOPICS`), unknown values simply add no topics; `context`
    #: is text the client read out of its own DOM, so it is capped here and
    #: again in `help_chat.answer`.
    tab: str | None = Field(default=None, max_length=40)
    context: str | None = Field(default=None, max_length=help_chat.MAX_CONTEXT_CHARS)
    #: The labels of the last few things done, newest last (composer awareness).
    actions: list[str] = Field(default_factory=list, max_length=10)


#: By (slim or full, the person's own shortcuts): the text names their keys. A few at most, one a browser.
_TOPICS_CACHE: dict[tuple, tuple[bytes, str]] = {}
_TOPICS_CACHE_MAX = 8


def _said_once(topic: dict) -> str:
    """A topic's keywords with each word once, and none its title or a longer keyword already holds, nor those that name
    nothing ("the"): "companion" stood 45 times in one entry, and "caption" is found inside "captions". The search looks
    for the typed letters in the title and the keywords together, so none is lost."""
    titled = topic["title"].lower().split()
    words = [w for w in dict.fromkeys(word.strip("(),") for word in topic["find"].split()) if w and w not in meaning.FILLER]
    held = [*titled, *words]
    return " ".join(w for w in words if w not in titled and not any(h.startswith(w) and h != w for h in held))


def _slim(topic: dict) -> dict:
    return {k: _said_once(topic) if k == "find" else v for k, v in topic.items() if k not in ("body", "image")}


def _haystack(topic: dict) -> str:
    return " ".join(str(topic[k]) for k in ("title", "lead", "find", "body", "path")).lower()


@router.get("/topics")
def topics(request: Request, slim: bool = False, q: str | None = Query(default=None, max_length=100)) -> Response:
    """Every help entry, grouped, for Settings, Help to list (INBOX 448): one
    source for the page and the Guide, where the page used to be a copy.

    The listing is fixed for the life of the process and one set of shortcuts, so it is encoded once and
    answered 304 to a repeat ask (L-general-120: 445 KB, built and encoded per call)."""
    #: `slim=true` leaves out each entry's text and picture: the Settings search lists and matches the titles, leads and keywords from
    #: 129 KB instead of 454 KB (L-general-514); the Help pane and the Guide ask for the whole.
    #: `q` answers the Settings search for the text the slim index leaves out: the slim records of the entries holding every word of it.
    if q is not None:
        terms = q.lower().split()
        found = [
            {"title": g["title"], "topics": [_slim(t) for t in g["topics"] if all(w in _haystack(t) for w in terms)]}
            for g in help_chat.help_listing()["groups"]
        ]
        return JSONResponse({"groups": [g for g in found if g["topics"]]} if terms else {"groups": []})
    key = (slim, shortcut_keys.current())
    if (made := _TOPICS_CACHE.get(key)) is None:
        listing = help_chat.help_listing()
        if slim:
            listing = {"groups": [{"title": g["title"], "topics": [_slim(t) for t in g["topics"]]} for g in listing["groups"]]}
        raw = json.dumps(listing, separators=(",", ":")).encode()
        made = (raw, '"' + hashlib.sha1(raw).hexdigest()[:16] + '"')
        if len(_TOPICS_CACHE) >= _TOPICS_CACHE_MAX:
            _TOPICS_CACHE.clear()
        _TOPICS_CACHE[key] = made
    raw, tag = made
    headers = {"ETag": tag, "Cache-Control": "no-cache"}
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    return Response(content=raw, media_type="application/json", headers=headers)


def _last_done(events) -> dict:  # noqa: ANN001
    """A turn's closing event alone, for the route that answers in one piece."""
    return {k: v for k, v in [e for e in events if e.get("type") == "done"][-1].items() if k != "type"}


@router.post("/ask")
def ask(body: AskBody, session: Session = Depends(get_session)) -> dict:
    history = [turn.model_dump(exclude_none=True) for turn in body.history]

    def answered(question: str) -> dict:
        try:
            return help_chat.answer(
                question,
                deps.get_model_manager().for_feature("guide"),
                deps.get_ollama(),
                history=onebox_guide.app_turns(history),
                tab=body.tab,
                context=body.context,
                actions=body.actions,
            )
        except ProviderError as exc:
            #: A closed tab or a model that failed: the model call was cut, which is
            #: not a server fault. The app's own help answers, with no traceback
            #: in the log (audit 1030 A40).
            logging.getLogger("tessellate.help").info("help/ask: the model call ended: %s", exc)
            return help_chat.offline_answer(question, body.tab, body.context)

    #: Held directives, the stream's own hook in one piece (`api/chat_held.py`).
    with typed_line.minding(session, body.question):
        placed = lambda q: _last_done(onebox_guide.guide(body, q, session, lambda asked: iter([{"type": "done", **answered(asked)}])))  # noqa: E731
        return chat_held.guide_once(shortcut_keys.by_name(body.question), history, session, placed)


@router.post("/ask/stream")
def ask_stream(body: AskBody, session: Session = Depends(get_session)) -> StreamingResponse:
    """The same turn as `/ask`, delivered as it is written.

    Reported of the Guide: the reply "will be blurted out really fast like it
    isnt streaming but just outputting at once", and the thinking "only shows
    up after the response is finished". `/ask` returns one object when the
    whole reply exists, so the panel could only fake the writing with a timer
    and could not show the thinking until there was nothing left to think
    about. `/ask` stays: it is the fallback the client uses when a stream
    cannot be opened, and the shape every test of this module already speaks.

    Newline-delimited JSON, the same wire format and the same
    no-buffering headers the chat stream uses, so one reader in the client
    can be taught both.
    """

    history = [turn.model_dump(exclude_none=True) for turn in body.history]

    def answered(question: str):
        return help_chat.answer_stream(
            question,
            deps.get_model_manager().for_feature("guide"),
            deps.get_ollama(),
            history=onebox_guide.app_turns(history),
            tab=body.tab,
            context=body.context,
            actions=body.actions,
        )

    def placed(question: str):
        return onebox_guide.guide(body, question, session, answered)

    def lines():
        #: Held directives, one hook (`api/chat_held.py`).
        for event in typed_line.stream_minding(session, body.question, chat_held.guide(shortcut_keys.by_name(body.question), history, session, placed)):
            yield json.dumps(event) + "\n"

    stop = activity.StopEvent()
    return StreamingResponse(
        stop_when_gone(stop, activity.tracked_stream("generation", "Answering in the Guide", lines(), stop_event=stop, stopped_line=activity.STOPPED_DONE)),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


@router.get("/sample-notebook")
def sample_notebook_state(session: Session = Depends(get_session)) -> dict:
    """How many sample notes are here, and whether they were ever added."""
    return {
        "live": len(sample_notebook.live_samples(session)),
        "added": bool(deps.get_config().get_preference(sample_notebook.SAMPLE_ADDED_KEY, False)),
    }


@router.post("/sample-notebook", status_code=201)
def add_sample_notebook(session: Session = Depends(get_session)) -> dict:
    """The sample notes (WORLD_CLASS_PLAN 25c); the seeding lives in `entry/sample_notebook`, which the chat act shares."""
    return sample_notebook.add_samples(session)


@router.delete("/sample-notebook")
def remove_sample_notebook(session: Session = Depends(get_session)) -> dict:
    """Every sample note still here, to the bin, where each can be restored."""
    samples = sample_notebook.live_samples(session)
    for entry in samples:
        manager.soft_delete_entry(session, entry)
    config = deps.get_config()
    dropped = sample_notebook.drop_emptied_categories(session, config.get_preference(sample_notebook.SAMPLE_CATEGORIES_KEY, []) or [])
    config.set_preference(sample_notebook.SAMPLE_CATEGORIES_KEY, [])
    return {"binned": len(samples), "ids": [entry.id for entry in samples], "categories_removed": dropped}
