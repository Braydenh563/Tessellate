"""Held directives on each conversational surface's wire (`ai/chat_directives`).

One hook a surface: Chat, Ask and the popup agent share `/chat/stream`
(`begin`, `replied`, `shaped` in `chat_service.stream_lines`); the Guide has
`guide` (`routes_help`); the documents assistant `assist`
(`routes_code_assist`). The writing desk has none on purpose: what it writes
is a draft, an edit, and a directive never reaches an edit (INBOX, the owner
2026-12-07: personas "should not affect autocorrect, document or other edits,
or rewrites").

Only the answer's own words change: `answer` deltas, `answer_final`, the
grounding rows' sentences (so the page still finds them in the answer), and
the Guide's reply. A tool's arguments, a card's preview and a note the turn
writes pass through as they came.

**Streamed**, a delta is held back to its last sentence end and sent
reshaped (`local`), so a word is never changed half-typed; at the end the
whole of it (`whole`: the short cut, the name, the pirate's lines) replaces
what was drawn, once, as `answer_final`, the event the page already reads.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable, Iterable, Iterator
from typing import Annotated

from pydantic import BaseModel, Field

from tessellate.ai import chat_directives
from tessellate.ai.chat_directives import Turn
from tessellate.api.chat_meta import meta_event
from tessellate.core.lazyre import lazy_compile

#: One held token on the wire: a key, "-key", or "name=Sam" (`chat_directives.clean`).
HeldToken = Annotated[str, Field(max_length=60)]
HeldList = list[HeldToken] | None


class HeldTurn(BaseModel):
    """The documents assistant's last exchange, sent back with the next ask."""

    question: str = Field(default="", max_length=4000)
    answer: str = Field(default="", max_length=20000)
    held: HeldList = Field(default=None, max_length=chat_directives.MAX_HELD)


class HeldReply(BaseModel):
    """What `POST /chat` adds to its response: the held list after this turn and the one-tap choice offered."""

    held: HeldList = Field(default=None, max_length=chat_directives.MAX_HELD)
    asks: list[str] = []


def _live(turn: Turn) -> Turn | None:
    """None for a turn nothing touches, so the plain path stays untouched."""
    return turn if (turn.held is not None or turn.keys or turn.reply is not None or turn.tail) else None


# Shaping one answer ---------------------------------------------------------

_END = lazy_compile(r"[.?!:](?=\s)|\n")


class _Shape:
    def __init__(self, turn: Turn, seed: str) -> None:
        self.turn, self.seed, self.keys = turn, seed, turn.keys
        self.raw = self.pending = self.shown = ""
        #: A model was told to be short (`prompt_line`) and wrote what it wrote: cutting it lost a gas warning
        #: and the line saying the model had stopped, so only the app's own words are cut.
        self.by_model = False

    def _whole(self, text: str) -> str:
        """The answer in the held shape, saying what the short-answers rule left out, with the tap that shows it."""
        if self.by_model:
            return chat_directives.whole(text, [k for k in self.keys if k != "brief"], self.seed)
        out = chat_directives.whole(text, self.keys, self.seed)
        left = chat_directives.short(text)[1] if "brief" in self.keys and text.strip() else 0
        if left and chat_directives.WHOLE_ASK not in self.turn.asks:
            self.turn.asks = [chat_directives.WHOLE_ASK, *self.turn.asks]
        return f"{out.rstrip()}\n\n{chat_directives.cut_line(left)}" if left else out

    def stream(self, delta: str) -> str:
        """What to send for one delta: the text up to its last sentence end,
        reshaped, held back while a code fence or a quote is open."""
        self.raw += delta
        if not self.keys:
            self.shown += delta
            return delta
        self.pending += delta
        cut = 0
        for m in _END.finditer(self.pending):
            head = self.shown + self.pending[: m.end()]
            if head.count("```") % 2 == 0 and head.count('"') % 2 == 0 and head.count("`") % 2 == 0:
                cut = m.end()
        if not cut:
            return ""
        part, self.pending = self.pending[:cut], self.pending[cut:]
        out = chat_directives.local(part, self.keys)
        self.shown += out
        return out

    def rest(self) -> str:
        part, self.pending = self.pending, ""
        out = chat_directives.local(part, self.keys) if part else ""
        self.shown += out
        return out

    def replaced(self, text: str) -> str:
        """An `answer_final` from the turn: the whole of it, reshaped."""
        self.raw, self.pending = text, ""
        self.shown = self._whole(text)
        return self.shown

    def finished(self) -> str:
        out = self._whole(self.raw)
        if self.turn.tail:
            out = f"{out.rstrip()}\n\n{self.turn.tail}" if out.strip() else self.turn.tail
        return out


def _regrounded(event: dict, keys: list[str]) -> dict:
    rows = event.get("sentences")
    if not keys or not isinstance(rows, list):
        return event
    fixed = [{**r, "sentence": chat_directives.local(r["sentence"], keys)} if isinstance(r, dict) and isinstance(r.get("sentence"), str) else r for r in rows]
    return {**event, "sentences": fixed}


def _asks_offer(offer: dict | None, asks: list[str]) -> dict:
    """The one-tap choice, with whatever offer the answer already made."""
    mine = {"kind": "ask", "label": "", "asks": list(asks)}
    if not isinstance(offer, dict):
        return mine
    if offer.get("kind") == "ask":
        return {**offer, "asks": [*asks, *[a for a in offer.get("asks") or [] if a not in asks]][:4]}
    return {**offer, "also": [*(offer.get("also") or []), mine]}


# Chat, Ask and the popup agent: /chat/stream ---------------------------------


def begin(body, session) -> Turn | None:  # noqa: ANN001
    """The hook's first half: the turn read, the question left to answer put
    in its place. None when nothing is held or asked (or a skill or plan runs,
    whose words are a run's, not a reply's)."""
    if getattr(body, "skill", None) or getattr(body, "plan", None):
        return None
    history = [t.model_dump(exclude_none=True) for t in body.history]
    turn = _live(chat_directives.begin(body.question, history, session, private=bool(body.private), acts=True, own_shorter=True, learns=True))
    if turn is not None and turn.question and turn.reply is None:
        body.question, body.raw_question = turn.question, None
        if turn.again:
            body.history = body.history[:-1]
    return turn


def _line(event: dict) -> str:
    return json.dumps(event) + "\n"


def _reply_events(turn: Turn) -> list[dict]:
    out = [{"type": "answer", "delta": turn.reply or ""}]
    if turn.held is not None:
        out.append({"type": "held", "held": turn.held})
    if turn.asks:
        out.append({"type": "offer", "offer": _asks_offer(None, turn.asks)})
    return out


async def replied(turn: Turn) -> AsyncIterator[str]:
    """The app's own answer to a directive, a cancel or a choice: no search, no model."""
    meta = meta_event(search_mode="command", ollama_running=False, composed=True)
    for event in ({"type": "status", "stage": "searching"}, meta, *_reply_events(turn), {"type": "done"}):
        yield _line(event)


def shaped(lines: Iterable[str], turn: Turn | None, seed: str = "") -> Iterator[str]:
    """The turn's NDJSON lines with the answer reshaped by the keys in force,
    the held list sent back before `done`, and the choice offered."""
    if turn is None:
        yield from lines
        return
    shape, offer = _Shape(turn, seed), None
    for line in lines:
        try:
            event = json.loads(line)
        except (TypeError, ValueError):
            yield line
            continue
        kind = event.get("type") if isinstance(event, dict) else None
        if kind == "answer" and isinstance(event.get("delta"), str):
            out = shape.stream(event["delta"])
            if out:
                yield _line({**event, "delta": out})
            continue
        if kind == "answer_final" and isinstance(event.get("text"), str):
            yield _line({**event, "text": shape.replaced(event["text"])})
            continue
        if kind == "meta":
            shape.by_model = bool(event.get("ollama_running")) and not event.get("composed")
        if kind in ("grounding", "grounding_live"):
            line = _line(_regrounded(event, shape.keys))
        if kind == "offer":
            offer = event.get("offer")
        if kind == "done":
            yield from _closing(shape, offer)
        yield line


def _closing(shape: _Shape, offer: dict | None) -> Iterator[str]:
    if rest := shape.rest():
        yield _line({"type": "answer", "delta": rest})
    final = shape.finished()
    if final != shape.shown:
        yield _line({"type": "answer_final", "text": final})
    if shape.turn.held is not None:
        yield _line({"type": "held", "held": shape.turn.held})
    if shape.turn.asks:
        yield _line({"type": "offer", "offer": _asks_offer(offer, shape.turn.asks)})


# Chat, one piece: POST /chat -----------------------------------------------------


def once(body, session, answer: Callable[[], dict], reply: Callable[[str], dict], leads: tuple[str, ...] = ()) -> dict:  # noqa: ANN001
    """The non-streaming route's hook, the stream's own in one piece: `answer()`
    is the turn's response as a dict, run with the directives in force and its
    prose reshaped; a directive, a cancel or a choice is `reply(text)` instead,
    no search and no model. The held list and the choice go back in the body."""
    turn = begin(body, session)
    if turn is not None and turn.reply is not None:
        return {**reply(turn.reply), "held": turn.held, "asks": list(turn.asks)}
    with chat_directives.scope(turn):
        out = answer()
    if turn is None:
        return out
    #: The app's own status lead stays word for word: only the answer under it is shaped.
    text = str(out.get("ai_response") or "")
    lead = next((f"{x}\n\n" for x in leads if text.startswith(f"{x}\n\n")), "")
    shape = _Shape(turn, body.question)
    shape.raw, shape.by_model = text[len(lead):], bool(out.get("ollama_running"))
    fixed = _regrounded({"sentences": out.get("sentence_grounding")}, shape.keys).get("sentences")
    return {**out, "ai_response": lead + shape.finished(), "sentence_grounding": fixed or out.get("sentence_grounding") or [], "held": turn.held, "asks": list(turn.asks)}


# The Guide: /help/ask/stream --------------------------------------------------


def _paired(history: list[dict]) -> list[dict]:
    """The Guide's role/content turns as question and answer pairs."""
    out: list[dict] = []
    for turn in history or []:
        if turn.get("role") == "user":
            out.append({"question": turn.get("content") or "", "answer": ""})
        elif turn.get("role") == "assistant" and out:
            out[-1]["answer"] = turn.get("content") or ""
            if isinstance(turn.get("held"), list):
                out[-1]["held"] = turn["held"]
    return out


def guide(question: str, history: list[dict], session, answer: Callable[[str], Iterable[dict]]) -> Iterator[dict]:  # noqa: ANN001
    """The Guide's hook: `answer(question)` is its own stream, run with the
    conversation's directives in force and its reply reshaped."""
    turn = _live(chat_directives.begin(question, _paired(history), session))
    if turn is None:
        yield from answer(question)
        return
    if turn.reply is not None:
        yield {"type": "delta", "text": turn.reply}
        yield {"type": "done", "content": turn.reply, "badges": [], "sources": [], "composed": True, **_guide_tail(turn, {})}
        return
    shape = _Shape(turn, question)
    for event in chat_directives.stepped(answer(turn.question or question), turn):
        if event.get("type") == "delta" and isinstance(event.get("text"), str):
            out = shape.stream(event["text"])
            if out:
                yield {**event, "text": out}
            continue
        if event.get("type") == "done":
            event = _guide_done(shape, event)
        yield event


def guide_once(question: str, history: list[dict], session, answer: Callable[[str], dict]) -> dict:  # noqa: ANN001
    """`guide` for the one-piece `/help/ask` fallback: `answer(question)`
    returns the whole reply, which goes through the same hook as a lone `done`."""
    events = guide(question, history, session, lambda q: iter([{"type": "done", **answer(q)}]))
    done = [e for e in events if e.get("type") == "done"][-1]
    return {k: v for k, v in done.items() if k != "type"}


def _guide_done(shape: _Shape, event: dict) -> dict:
    """The Guide draws `done.content` as the reply, so the whole of it goes there."""
    shape.raw, shape.by_model = str(event.get("content") or shape.raw), not event.get("composed")
    return {**event, "content": shape.finished(), **_guide_tail(shape.turn, event)}


def _guide_tail(turn: Turn, event: dict) -> dict:
    out: dict = {}
    if turn.held is not None:
        out["held"] = turn.held
    if turn.asks:
        #: The choice is answered in the Guide itself, so its chips ask here.
        out["asks"], out["asks_to"] = list(turn.asks), "guide"
    return out


# The documents assistant: /documents/{id}/code-assist --------------------------


def assist(question: str, last: HeldTurn | None, session, answer: Callable[[str], dict]) -> dict:  # noqa: ANN001
    """The documents assistant's hook: its prose reshaped, its code never
    (a proposed change is an edit). Only a typed ask is read for directives."""
    history = [last.model_dump(exclude_none=True)] if last is not None else []
    turn = _live(chat_directives.begin(question, history, session))
    if turn is not None and turn.reply is not None:
        return {"kind": "answer", "text": turn.reply, "held": turn.held, "asks": turn.asks}
    with chat_directives.scope(turn):
        body = answer(turn.question if turn is not None and turn.question else question)
    if turn is None:
        return body
    if isinstance(body.get("text"), str) and body.get("kind") != "tool":
        shape = _Shape(turn, question)
        shape.raw, shape.by_model = body["text"], True
        body = {**body, "text": shape.finished()}
    return {**body, "held": turn.held, "asks": turn.asks}
