"""One box answers either kind, and says which it used (L-general-3110).

`ai/question_source.py` chooses where a question is answered from; this module is where the two boxes meet:

- Chat's turn (`lines`, around `chat_service._stream_lines`) hands a question about the app to the app's own help,
  with no note read or put in a prompt, and every turn ends with one `source` event: what its answer drew on.
- The Guide's turn (`guide`) hands a question about the notebook, or one that asks for both, to Chat's own turn.

**What was used is read from the answer, not from the choice**: a sentence that cites a note is from the notes, and
the paths that say the app's own words say so as they answer (`_StreamRequest.drew`, or `from` on their event). The choice settles only a turn
that left no trace (a count, a miss). A greeting, an act or a skill draws on neither, and carries no label.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import replace

from tessellate.ai import acts, app_howto, capability, guide_lead, help_chat, intent, question_source, setting_asks
from tessellate.ai.question_source import APP, BOTH, NEITHER, NOTES
from tessellate.api import chat_held
from tessellate.api.chat_meta import meta_event
from tessellate.api.chat_request import ChatRequest, ChatTurn, _in_full, _StreamRequest
from tessellate.core import deps, private_turn
from tessellate.core.config import user_now

#: The one wording, for the page and for a reader of the wire.
LABELS = {
    NOTES: "From your notes",
    APP: "From the app",
    BOTH: "From your notes and the app",
    NEITHER: "Not from your notes or the app",
}
#: A question, or a follow-on said as one, not a bare name.
_ASKS = re.compile(r"^\W*(?:and |so |but |also |then )?(?:how|what|where|when|why|which|who|can|could|do|does|is|are|will|should|would)\b", re.I)
_DELTA = {"answer", "answer_final"}


def merged(used: list[str]) -> str:
    """What a reply of several parts used."""
    drew = {part for one in used for part in ((NOTES, APP) if one == BOTH else (one,))}
    if {NOTES, APP} <= drew:
        return BOTH
    return next((one for one in (NOTES, APP, NEITHER) if one in drew), "")


def event(used: str) -> dict:
    return {"type": "source", "used": used, "label": LABELS[used]}


# --- Chat, Ask and the popup agent ---------------------------------------------


def _last(history: list[dict]) -> dict:
    return history[-1] if history else {}


def _reads(req: _StreamRequest) -> bool:
    """Whether this turn is a question to place: not a skill, a picture, something attached or an act."""
    body = req.body
    if req.skill or req.images_raw or body.answering_agent or body.note_ids or body.document_ids or body.file_ids:
        return False
    if body.media_file_ids or body.board_ids or body.thing_refs or body.path_steps or body.scope or body.as_of is not None:
        return False
    return bool((req.question or "").strip()) and not _is_act(req.question, req.history)


def _is_act(question: str, history: list[dict] | None = None) -> bool:
    return acts.parse(question, user_now(deps.get_config()), history or []) is not None


def lines(req: _StreamRequest, run: Callable[[_StreamRequest], Iterator[str]]) -> Iterator[str]:
    """One turn of Chat, answered from the source its question asks for, its label before `done`."""
    if _reads(req):
        req = _placed(req)
    said = _app_lines(req) if req.choice is not None and _the_guides(req) else run(req)
    yield from _labelled(req, said)


def _placed(req: _StreamRequest) -> _StreamRequest:
    last = _last(req.history)
    choice = question_source.choose(req.session, req.question, last.get("used"), str(last.get("question") or ""))
    asked = choice.question
    if choice.used == APP and (read := question_source.read_as(asked)) != asked and setting_asks.names_one(read):
        asked = read  # "wich model r u using" is read by its words, which a slip hides (`setting_asks`)
    if asked != req.question:
        req = replace(req, question=asked, body=req.body.model_copy(update={"question": asked}))
    req.choice = choice
    return req


def _the_guides(req: _StreamRequest) -> bool:
    """Whether the Guide writes this turn: a question about the app with a model to say it, or a follow-on to an
    answer about the app. With no model Chat's own readers say the app's help, and turn here on a miss."""
    if req.choice.used != APP or setting_asks.names_one(req.question) or not _app_topics(req):
        return False
    #: "Notebook stats" is a listing said by its name, which Chat's own readers draw with a model up or not.
    if not req.choice.sure and not _ASKS.match(req.question):
        return False
    #: After any other turn the follow-on readers take "it" in "how do I make flashcards for it" for the last note.
    return bool(req.choice.before or req.history) or not (req.body.composer_only or req.body.answer_from == "notes" or not req.ollama.is_running())


def _asked_of_the_app(req: _StreamRequest) -> str:
    return question_source.read_as(question_source.about_the_app(replace(req.choice, question=req.question)))


def _app_topics(req: _StreamRequest) -> list[dict]:
    return help_chat.topics_for(_asked_of_the_app(req))


def _app_lines(req: _StreamRequest) -> Iterator[str]:
    """A whole turn from the app's own help: no note is searched, read or put in a prompt."""
    req.drew.add(APP)
    by_model = req.ollama.is_running() and not req.body.composer_only and req.body.answer_from != "notes"
    yield _line({"type": "status", "stage": "searching"})
    served = req.model_manager.served_chat_model(req.ollama) if by_model else None
    yield _line(meta_event(search_mode="command", ollama_running=bool(req.ollama.is_running()), composed=not by_model, answered_by=served))
    text = ""
    for said in _guide_events(req) if by_model else app_events(req):
        if said["type"] in _DELTA:
            text = said.get("text") or text + str(said.get("delta") or "")
        yield _line(said)
    _save(req, text, composed=not by_model)
    yield _line({"type": "done"})


def app_events(req: _StreamRequest) -> list[dict]:
    """The app's help as Chat says it with no model: its words, and a button to the place."""
    asked = _asked_of_the_app(req)
    said = app_howto.said(asked)
    return [{"type": "answer", "delta": said["text"]}, *([{"type": "offer", "offer": said["offer"]}] if said["offer"] else [])]


def instead_of_a_miss(req: _StreamRequest) -> list[dict] | None:
    """The app's help where the notes answered nothing and the question reads as the app's."""
    if req.choice is None or req.choice.used != APP or not _app_topics(req):
        return None
    req.drew.add(APP)
    return app_events(req)


def _guide_events(req: _StreamRequest) -> Iterator[dict]:
    """The model over the help topics (`help_chat.answer_stream`), as Chat's events."""
    history = [turn for t in req.history for turn in ({"role": "user", "content": t.get("question")}, {"role": "assistant", "content": t.get("answer")})
               if t.get("used") == APP]
    streamed = ""
    for said in help_chat.answer_stream(_asked_of_the_app(req), req.model_manager, req.ollama, history=history):
        if said["type"] == "thinking":
            yield {"type": "thinking", "delta": said["text"]}
        elif said["type"] == "delta":
            streamed += said["text"]
            yield {"type": "answer", "delta": said["text"]}
        elif said["type"] == "done":
            if said.get("content") and said["content"].strip() != streamed.strip():
                yield {"type": "answer_final", "text": said["content"]} if streamed else {"type": "answer", "delta": said["content"]}
            if offer := app_howto.offer(said.get("badges") or []):
                yield {"type": "offer", "offer": offer}


def _save(req: _StreamRequest, text: str, *, composed: bool) -> None:
    """The Ask box keeps the turn as it keeps any other, with no note under it."""
    from tessellate.api import chat_service_parts
    from tessellate.api.chat_said import _save_ask_turn

    if not req.body.notes_only or req.body.peek or not text.strip() or private_turn.active() or chat_service_parts.inside():
        return
    prepared = {"raw_results": [], "search_mode": "command", "when_phrase": "", "match_info": {}, "connected_ids": []}
    _save_ask_turn(req.session, _in_full(req), text.strip(), prepared, [], composed=composed)


def _line(said: dict) -> str:
    return json.dumps(said) + "\n"


#: An event that says the turn did something or asked for a yes: it answered no question, so it names no source.
_NO_ANSWER = {"act", "confirm", "tool", "step", "plan", "navigate", "run_skill", "run_plan", "hint"}


class _Seen:
    """What one turn's events show of where its answer came from."""

    def __init__(self, req: _StreamRequest) -> None:
        self.req = req
        self.kinds: set[str] = set()
        self.cited = self.offered = False

    def see(self, said: dict) -> None:
        self.kinds.add(str(said.get("type")))
        if said.get("type") == "grounding" and said.get("sentences"):
            self.cited = True

    def used(self) -> str:
        if self.cited:
            return BOTH if APP in self.req.drew else NOTES
        if self.req.drew:
            return merged(sorted(self.req.drew))
        choice = self.req.choice
        if choice is None or "answer" not in self.kinds or self.kinds & _NO_ANSWER or "web_sources" in self.kinds:
            return ""
        if not intent.needs_retrieval(intent.classify(self.req.question)) and choice.used != APP:
            return ""
        #: A question about the app that the help has nothing on was looked for in the notes, and says so.
        return NOTES if choice.used == APP and not (choice.sure and _app_topics(self.req)) else choice.used

    def other(self) -> str:
        """The chip that asks the other source, once, under a turn whose question could have meant either."""
        choice = self.req.choice
        if self.offered or choice is None or choice.sure:
            return ""
        return replace(choice, used=self.used()).other


def _labelled(req: _StreamRequest, said: Iterator[str]) -> Iterator[str]:
    seen = _Seen(req)
    #: "Which model are you using" is answered from the settings, by the app: the notes its search found are not its
    #: sources and the model did not write it.
    settings_only = req.choice is not None and req.choice.used == APP and setting_asks.events(req.question, deps.get_config(), True) is not None
    for line in said:
        try:
            one = json.loads(line)
        except (TypeError, ValueError):
            yield line
            continue
        if (said_by := one.pop("from", None)) is not None:
            #: A reader deep in the turn says its words are the app's; the mark is for here, not for the page.
            req.drew.add(said_by)
            line = _line(one)
        if settings_only and one.get("type") == "meta":
            one = {**one, "raw_results": [], "match_info": {}, "connected_ids": [], "composed": True, "answered_by": None}
            line = _line(one)
        seen.see(one)
        if one.get("type") in ("grounding", "offer") and (ask := seen.other()):
            seen.offered = True
            line = _line(_with_ask(one, ask))
        if one.get("type") == "done":
            if ask := seen.other():
                yield _line({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [ask]}})
            if used := seen.used():
                yield _line(event(used))
        yield line


def _with_ask(one: dict, ask: str) -> dict:
    if one["type"] == "offer":
        return {**one, "offer": chat_held.asks_offer(one.get("offer"), [ask])}
    return {**one, "next": [ask, *[n for n in one.get("next") or [] if n != ask]][:4]}


# --- the Guide -----------------------------------------------------------------


def guide(body, question: str, session, helped: Callable[[str], Iterator[dict]]) -> Iterator[dict]:  # noqa: ANN001
    """One turn of the Guide's box: the app's own help (`helped`), or Chat's turn for anything else."""
    if help_chat.social_reply(question) or (_is_act(question) and not guide_lead.asks_notes(question)):
        yield from helped(question)
        return
    last = next((t for t in reversed(body.history) if t.role == "assistant"), None)
    before = next((t.content for t in reversed(body.history) if t.role == "user"), "")
    choice = question_source.choose(session, question, last.used if last else None, before, lean=APP)
    if len(question_source.parts(question)) < 2 and _stays(choice, question):
        yield from _helped(choice, helped)
        return
    yield from _chat_as_guide(body, choice.question if choice.question else question, session)


def _stays(choice, question: str) -> bool:  # noqa: ANN001
    """The help answers a question about the app, except one about the model, web search or privacy here: Chat's own
    readers know those from the settings."""
    return choice.used == APP and not setting_asks.names_one(question_source.read_as(question)) and not _privacy(question)


def _privacy(question: str) -> bool:
    row = next(one for one in capability.CAPABILITIES if one.key == "privacy")
    return bool(capability.privacy_line(question)) or (capability.asks(question) and bool(row.words.search(question)))


def app_turns(rows: list[dict]) -> list[dict]:
    """The Guide's history without what came from the notes: no word of a note reaches a prompt about the app."""
    out: list[dict] = []
    for row in rows:
        if row.get("role") == "assistant" and row.get("used") in (NOTES, BOTH):
            while out and out[-1].get("role") == "user":
                out.pop()
            continue
        out.append(row)
    return out


def _helped(choice, helped: Callable[[str], Iterator[dict]]) -> Iterator[dict]:  # noqa: ANN001
    for said in helped(question_source.about_the_app(choice)):
        if said.get("type") == "done":
            by = None if said.get("composed") else deps.get_model_manager().for_feature("guide").utility_model()
            said = {**said, "source": _bare(choice.used), "answered_by": by}
            if other := choice.other:
                said.update(asks=[other], asks_to="guide")
        yield said


def _bare(used: str) -> dict:
    return {"used": used, "label": LABELS[used]}


#: A listing said for a view to open, which only a tab's own chat can do ("show my reminders").
_SHOW = re.compile(r"^\W*(?:show|see|open|give)(?: me)?\s+", re.I)


def _as_chat(body, question: str) -> ChatRequest:  # noqa: ANN001
    """The Guide's turn as Chat's request: its role and content rows paired, no tools."""
    turns: list[ChatTurn] = []
    asked = ""
    for row in body.history:
        if row.role == "user":
            asked = row.content
        elif row.role == "assistant" and asked:
            turns.append(ChatTurn(question=asked, answer=row.content, used=row.used, frame=row.frame, held=row.held))
            asked = ""
    return ChatRequest(question=_SHOW.sub("list ", question, count=1) if _is_act(question) else question, history=turns, use_tools=False)


def _chat_as_guide(body, question: str, session) -> Iterator[dict]:  # noqa: ANN001
    """Chat's own turn for `question`, as the Guide's events."""
    from tessellate.api import chat_service

    text, done = "", {"badges": [], "sources": [], "system": None}
    asks: list[str] = []
    for line in chat_service.turn_lines(_as_chat(body, question), session):
        said = json.loads(line)
        kind = said.get("type")
        if kind == "thinking":
            yield {"type": "thinking", "text": said.get("delta") or ""}
        elif kind == "answer" and said.get("delta"):
            text += said["delta"]
            yield {"type": "delta", "text": said["delta"]}
        elif kind == "answer_final":
            text = said.get("text") or ""
        elif kind == "meta":
            done["composed"] = bool(said.get("composed")) or not said.get("answered_by")
            done["answered_by"] = None if done["composed"] else said["answered_by"]
        elif kind == "grounding":
            asks += said.get("next") or []
        elif kind == "offer":
            asks += _offered(said.get("offer"), done["badges"])
        elif kind == "frame":
            done["frame"] = said.get("frame")
        elif kind == "source":
            done["source"] = {"used": said["used"], "label": said["label"]}
        elif kind in ("act", "confirm"):
            asks, done["asks_to"] = [question], "chat"
    if asks:
        done = {"asks_to": "guide", **done, "asks": list(dict.fromkeys(asks))[:4]}
    yield {"type": "done", **done, "content": text.strip()}


def _offered(offer: dict | None, badges: list[dict]) -> list[str]:
    """The questions in an offer; its places become the Guide's own chips."""
    out: list[str] = []
    for one in [offer or {}, *((offer or {}).get("also") or [])]:
        out += one.get("asks") or []
        if badge := app_howto.badge(one):
            badges.append(badge)
    return out
