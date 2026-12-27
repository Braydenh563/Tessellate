"""One box answers either kind, and says which it used (L-general-3110).

`ai/question_source.py` chooses where a question is answered from; this module is where the two boxes meet:

- Chat's turn (`lines`, around `chat_service._stream_lines`) hands a question about the app to the app's own help,
  with no note read or put in a prompt, and every turn ends with one `source` event: what its answer drew on.
- The Guide's turn (`onebox_guide.guide`) hands a question about the notebook, or one that asks for both, to Chat's
  own turn. It stands above Chat's turn and this module below it, so neither imports its way back.

**What was used is read from the answer, not from the choice**: a sentence that cites a note is from the notes, and
the paths that say the app's own words say so as they answer (`_StreamRequest.drew`, or `from` on their event). The choice settles only a turn
that left no trace (a count, a miss). A greeting, an act or a skill draws on neither, and carries no label.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import replace

from tessellate.ai import acts, app_howto, capability, general_ask, help_chat, intent, question_source, setting_asks
from tessellate.ai.question_source import APP, BOTH, NEITHER, NOTES
from tessellate.api import chat_general, chat_held
from tessellate.api.chat_meta import meta_event
from tessellate.api.chat_request import _StreamRequest
from tessellate.core import deps
from tessellate.core.config import user_now

#: The one wording, for the page and for a reader of the wire.
LABELS = {
    NOTES: "From your notes",
    APP: "From the app",
    BOTH: "From your notes and the app",
    NEITHER: "Not from your notes or the app",
}
_DELTA = {"answer", "answer_final"}


def merged(used: list[str]) -> str:
    """What a reply of several parts used."""
    drew = {part for one in used for part in ((NOTES, APP) if one == BOTH else (one,))}
    if {NOTES, APP} <= drew:
        return BOTH
    return next((one for one in (NOTES, APP, NEITHER) if one in drew), "")


def label_for(used: str, said: object = None) -> str:
    """The chip's words. `said` is the label of an earlier event: "" there means the answer's own line has said it."""
    return "" if said == "" and used == NEITHER else LABELS[used]


def event(used: str, label: str | None = None) -> dict:
    return {"type": "source", "used": used, "label": label_for(used, label)}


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
    return bool((req.question or "").strip()) and not is_act(req.question, req.history)


def is_act(question: str, history: list[dict] | None = None) -> bool:
    return acts.parse(question, user_now(deps.get_config()), history or []) is not None


def lines(req: _StreamRequest, run: Callable[[_StreamRequest], Iterator[str]], save: Callable[..., None]) -> Iterator[str]:
    """One turn of Chat, answered from the source its question asks for, its label before `done`. `run` is Chat's own
    turn and `save` keeps an Ask box's (`chat_service`)."""
    if _reads(req):
        req = _placed(req)
    said = _app_lines(req, save) if req.choice is not None and _the_guides(req) else run(req)
    yield from _labelled(req, said)


def _placed(req: _StreamRequest) -> _StreamRequest:
    last = _last(req.history)
    choice = question_source.choose(req.session, req.question, last.get("used") or (NOTES if last.get("frame") else None), str(last.get("question") or ""))
    #: The same words are left as typed: a pasted list keeps its lines.
    asked = req.question if choice.question == " ".join((req.question or "").split()) else choice.question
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
    #: "Can you search the web" is answered from what is switched on here, which Chat hands its model as a fact, first
    #: question or fifth. The example asked for after the whole tour is Chat's own too (L-chat-3654).
    if capability.asks(req.question) or chat_general.is_own_example(req.body):
        return False
    #: "Notebook stats" is a listing said by its name, which Chat's own readers draw with a model up or not.
    if not req.choice.sure and not question_source.ASKS.match(req.question):
        return False
    #: "Does a reminder repeat every week" is how one works, which Chat's readers would answer with a list of them.
    if intent.asks_the_kind(req.question):
        return True
    #: After any other turn the follow-on readers take "it" in "how do I make flashcards for it" for the last note.
    return bool(req.choice.before or req.history) or not (req.body.composer_only or req.body.answer_from == "notes" or not req.ollama.is_running())


def _asked_of_the_app(req: _StreamRequest) -> str:
    return question_source.read_as(question_source.about_the_app(replace(req.choice, question=req.question)))


def _app_topics(req: _StreamRequest) -> list[dict]:
    asked = _asked_of_the_app(req)
    if asked not in req.app_topics:
        req.app_topics[asked] = help_chat.topics_for(asked)
    return req.app_topics[asked]


def _app_lines(req: _StreamRequest, save: Callable[..., None]) -> Iterator[str]:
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
    save(req, text, composed=not by_model)
    yield _line({"type": "done"})


def app_events(req: _StreamRequest) -> list[dict]:
    """The app's help as Chat says it with no model: its words, and a button to the place."""
    asked = _asked_of_the_app(req)
    said = app_howto.said(asked)
    return [{"type": "answer", "delta": said["text"]}, *([{"type": "offer", "offer": said["offer"]}] if said["offer"] else [])]


def of_neither(req: _StreamRequest) -> bool:
    return req.choice is not None and req.choice.used == NEITHER


def first_of_the_app(req: _StreamRequest) -> bool:
    return req.choice is not None and req.choice.used == APP and req.choice.sure and not req.history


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


def _line(said: dict) -> str:
    return json.dumps(said) + "\n"


#: An event that says the turn did something or asked for a yes: it answered no question, so it names no source.
_NO_ANSWER = {"act", "confirm", "tool", "step", "plan", "navigate", "run_skill", "run_plan", "hint"}


class _Seen:
    """What one turn's events show of where its answer came from."""

    def __init__(self, req: _StreamRequest) -> None:
        self.req = req
        self.kinds: set[str] = set()
        self.cited = self.offered = self.ranked = False
        self.text = ""

    def see(self, said: dict) -> None:
        self.kinds.add(str(said.get("type")))
        self.ranked |= said.get("panel") == "ranking"
        if said.get("type") == "grounding" and said.get("sentences"):
            self.cited = True
        if said.get("type") == "answer":
            self.text += str(said.get("delta") or "")
        elif said.get("type") == "answer_final":
            self.text = str(said.get("text") or "")

    @property
    def marked(self) -> bool:
        """The answer says itself that no note is behind it, so a label that says so too is the same words twice."""
        return not self.cited and self.text.rstrip().endswith(general_ask.NONE_USED)

    def used(self) -> str:
        if self.cited:
            return BOTH if APP in self.req.drew else NOTES
        if self.marked:
            return NEITHER
        if "asked_back" in self.req.drew:
            return ""  #: "I did not catch what that was after" is a question, and comes from nowhere.
        if self.req.drew:
            return merged(sorted(self.req.drew))
        choice = self.req.choice
        if choice is None or "answer" not in self.kinds or self.kinds & _NO_ANSWER or "web_sources" in self.kinds:
            return ""
        if not intent.needs_retrieval(intent.classify(self.req.question)) and choice.used not in (APP, NEITHER):
            return ""
        #: A question about the app that the help has nothing on was looked for in the notes, and says so.
        return NOTES if choice.used == APP and not (choice.sure and _app_topics(self.req)) else choice.used

    def other(self) -> str:
        """The chip that asks the other source, once, under a turn whose question could have meant either."""
        choice = self.req.choice
        #: A ranking of the notebook's own tags or categories could not have meant the app; "most used" and "where are" could.
        if self.offered or choice is None or choice.sure or self.ranked and not {"used", "where"} & set(choice.question.lower().split()):
            return ""
        return replace(choice, used=self.used()).other


def kept_mode(req: _StreamRequest, prepared: dict) -> str:
    """The search mode an Ask box turn is saved with: "app" when the app's help answered and no note did (L-chat-7910)."""
    app = APP in req.drew or (req.choice is not None and req.choice.used == APP)
    return "app" if app and not prepared["raw_results"] else prepared["search_mode"]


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
                yield _line(event(used, "" if seen.marked else None))
        yield line


def _with_ask(one: dict, ask: str) -> dict:
    if one["type"] == "offer":
        return {**one, "offer": chat_held.asks_offer(one.get("offer"), [ask])}
    return {**one, "next": [ask, *[n for n in one.get("next") or [] if n != ask]][:4]}
