"""A message of several asks, answered ask by ask (L-chat-632), model or none (L-chat-634).

The owner, 2026-12-13: "can it also do multiple things like if I ask what are
my notebook statistics and can you show me the last 12 notes I wrote??" and
"the ai should be able to do the same and better in the same cool ui layouts".
Measured before this on the 1212 notebook: of six two-part messages, four were
answered on one part only ("show my reminders and list my goals" gave the
reminders), because each route takes the whole message and the composer's own
part-by-part answer (`composer._multi`) is reached only when no route did.

Now the message is split before any route reads it (`composer.asked_parts`:
"and", "also", "then", a comma or a question mark before an ask word), each
part runs as its own full turn, exactly as if asked alone, and the reply
streams each answer under the person's own words for it in bold, in the order
asked, then one merged sources, grounding and "why". With a model on, each
part is the same turn a model answers alone, so a part the records reader
answers keeps its facts word for word (CHAT_PLAN decision 75). A part that
points back ("where does he climb") is given the part before as history.
An act that changes something ("rename X and tag Y") is left to `two_acts`,
which confirms the first and offers the second; a skill and a slash command
are left whole.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from types import SimpleNamespace

from tessellate.ai import acts, chat_directives, composer_dialogue, shared_verb
from tessellate.ai.composer import MAX_PARTS, asked_parts, composer_long
from tessellate.api import bounds, chat_general, chat_items, chat_turn, onebox
from tessellate.api.chat_request import ChatTurn, _in_full
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.lazyre import lazy_compile

#: The verb of a part that would open a view, said as a listing instead.
_SHOW = lazy_compile(r"^(?:(?:can|could) you |please )?(?:show(?: me)?|open|go to|take me to|bring up|pull up) ", re.I)
#: A part that names someone or something only by a pronoun leans on the part before ("how many people live there").
_POINTS_BACK = lazy_compile(r"\b(?:he|she|they|him|her|them|his|hers|their|it|its|(?<!is )(?<!are )(?<!was )(?<!were )there)\b", re.I)
#: Events said once for the whole reply, from the first part that has one.
_ONCE = frozenset({"status", "offer", "held"})
#: Events joined at the end, or dropped: a reply of several parts stays in Chat, so no part navigates
#: away, and a part's live citations give way to the reply's one grounding.
_HELD_BACK = frozenset({"meta", "answer", "answer_final", "grounding", "grounding_live", "why", "frame", "done", "navigate", "source"})
#: The most characters of an earlier part's answer carried as history.
_CARRIED = 2000


def several(question: str) -> bool:
    """Whether one message asks more than one question, each answered from its own source."""
    return len(asked_parts(question or "")) > 1


def parts(req) -> list[tuple[str, str]]:  # noqa: ANN001  # a _StreamRequest
    """`(said, asked)` for each ask of a turn of two or more, else []. `asked`
    is what that part's turn is given: the person's words, or "list my
    reminders" for a "show my reminders" that would open the view, since a
    reply of several parts is read in Chat. "What time on Scafell Pike" gets the first part's "do I start"."""
    if req.skill or req.body.peek:
        return []
    question = str(req.question or "")
    if question.lstrip().startswith("/"):
        return []
    found = asked_parts(question)
    if len(found) < 2:
        return []
    if _POINTS_BACK.search(found[1]) and chat_general.is_one_lesson(req, found, chat_turn.model_may_run() and not req.body.composer_only):
        return []  # "what is recursion and how does it work" is one lesson, not two
    now = user_now(deps.get_config())
    read = [acts.parse(part, now, req.history) for part in found]
    if any(_changes(act) for act in read):
        return []
    asked = [found[0], *(shared_verb.completed(before, part) for before, part in zip(found, found[1:]))]
    return [(part, _SHOW.sub("list ", part, count=1) if act else whole) for part, whole, act in zip(found, asked, read)]


def _changes(act: dict | None) -> bool:
    """An act that changes the notebook; "show my reminders" only opens a view, so it is read as an ask."""
    return bool(act) and act.get("intent") != "navigate"


def _label(part: str) -> str:
    said = part.strip().rstrip("?.! ")
    return f"**{said[:1].upper()}{said[1:]}?**"


def _events(lines: Iterator[str]) -> Iterator[dict]:
    for line in lines:
        if isinstance(line, str) and line.strip():
            try:
                yield json.loads(line)
            except ValueError:
                continue


def _meta(metas: list[dict]) -> dict | None:
    if not metas:
        return None
    merged = dict(metas[0])
    seen: set = set()
    rows: list = []
    for meta in metas:
        for row in meta.get("raw_results") or []:
            #: A document's id is another table's: note 2 and document 2 are two rows (`chat_items.ref`).
            key = chat_items.ref(SimpleNamespace(id=row.get("id"), kind=row.get("kind"), kind_source=row.get("kind_source"), kind_ref=row.get("kind_ref"))) if isinstance(row, dict) else id(row)
            if key not in seen:
                seen.add(key)
                rows.append(row)
        merged["match_info"] = {**(meta.get("match_info") or {}), **(merged.get("match_info") or {})}
    merged["raw_results"] = rows
    return merged


def _sentences(found: list[dict]) -> list:
    seen: set = set()
    out: list = []
    for row in (row for event in found for row in event.get("sentences") or []):
        key = (row.get("note_id"), row.get("start"), row.get("sentence"))
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out


def _support(found: list[dict]) -> dict | None:
    support = [e["support"] for e in found if isinstance(e.get("support"), dict)]
    if not support:
        return None
    return {
        **support[0],
        "supported": sum(int(s.get("supported") or 0) for s in support),
        "sentences": sum(int(s.get("sentences") or 0) for s in support),
        "unsupported": [u for s in support for u in s.get("unsupported") or []],
    }


def _grounding(found: list[dict]) -> dict | None:
    """One grounding event for the reply: every part's cited sentences, its next asks and its support, summed."""
    if not found:
        return None
    nexts: list = []
    for event in found:
        nexts += [n for n in event.get("next") or [] if n not in nexts]
    merged = {**found[0], "sentences": _sentences(found), "next": nexts[:4]}
    if support := _support(found):
        merged["support"] = support
    return merged


class _Reply:
    """The reply being streamed: the text so far, and what is joined at the end."""

    def __init__(self, count: int) -> None:
        self.count = count
        self.text = ""
        self.held: list[dict] = []
        self.once: set[str] = set()
        self.stopped = False

    def _said(self, delta: str) -> dict:
        self.text += delta
        return {"type": "answer", "delta": delta}

    def _final(self, start: int, event: dict) -> dict:
        """The server replaced this part's text (a trimmed greeting): the whole reply is said again once."""
        self.text = self.text[:start] + str(event.get("text") or "")
        return {"type": "answer_final", "text": self.text}

    def part(self, i: int, said: str, events: Iterator[dict]) -> Iterator[dict]:
        """One part: its label, then its events as they come."""
        yield self._said(("\n\n" if i else "") + _label(said) + "\n")
        start = len(self.text)
        for event in events:
            kind = event.get("type")
            if kind == "answer" and event.get("delta"):
                yield self._said(str(event["delta"]))
            elif kind == "answer_final":
                yield self._final(start, event)
            elif event.get("stopped"):  # Stop ends the reply, not this part alone (L-chat-3659)
                self.stopped = True
                yield event
                return
            elif kind in _HELD_BACK:
                self.held.append(event)
            elif kind not in self.once:
                self.once.update({kind} & _ONCE)
                yield event
        if len(self.text) == start:
            yield self._said("I found nothing for that.")

    def close(self, answered: int) -> Iterator[dict]:
        """Once all parts are said: the parts left over, the merged sources, the last frame, the grounding, why, done."""
        if left := composer_long.left_line(self.count - answered):
            yield self._said("\n\n" + left)
        of = lambda kind: [e for e in self.held if e.get("type") == kind]  # noqa: E731
        metas = of("meta")
        if len(metas) > 1 and (meta := _meta(metas)):
            yield meta
        yield from of("frame")[-1:]
        if grounding := _grounding(of("grounding")):
            yield grounding
        if used := onebox.merged([str(e.get("used")) for e in of("source")]):
            yield onebox.event(used, "" if any(e.get("label") == "" for e in of("source")) else None)
        if whys := [line for e in of("why") for line in e.get("lines") or []]:
            yield {"type": "why", "lines": [{"at": 0, "text": f"Read the message as {self.count} asks, answered one by one."}, *whys]}
        yield {"type": "done"}


def stream(asked: list[tuple[str, str]], turn: Callable[[str, list[dict]], Iterator[str]]) -> Iterator[dict]:
    """The reply's events: each of the first `MAX_PARTS` asks run as its own
    turn (`turn(question, earlier)`) and streamed under the person's words for it."""
    reply = _Reply(len(asked))
    earlier: list[dict] = []
    for i, (said, part) in enumerate(asked[:MAX_PARTS]):
        carried = earlier[-1:] if _POINTS_BACK.search(part) or composer_dialogue.composer_carry.names_no_subject(part) else []
        start, held = len(reply.text), len(reply.held)
        yield from reply.part(i, said, _events(turn(part, carried)))
        if reply.stopped:
            return
        #: The first part's sources go out at once, so the page shows them while the rest are answered.
        if i == 0 and (metas := [e for e in reply.held if e.get("type") == "meta"]):
            yield metas[0]
        #: The part's frame goes with it: "what's the budget" is asked of what the part before was about (audit a1).
        frame = next((e.get("frame") for e in reversed(reply.held[held:]) if e.get("type") == "frame"), None)
        used = next((e.get("used") for e in reply.held[held:] if e.get("type") == "source"), None)
        earlier.append({**({"frame": frame} if frame else {}), **({"used": used} if used else {}), "question": said, "answer": reply.text[start:].strip().split("\n", 1)[-1].strip()[:_CARRIED]})
    yield from reply.close(min(len(asked), MAX_PARTS))


#: Set while a part's own turn runs: the Ask box saves the reply once, whole, never a part as its own turn.
_PART: ContextVar[bool] = ContextVar("tessellate_reply_part", default=False)


def inside() -> bool:
    """True inside one part's turn of a reply of several (`chat_service._settle_turn` saves no Ask turn then)."""
    return _PART.get()


def _stepped(lines: Iterator[str]) -> Iterator[str]:
    """`lines` advanced with `_PART` set: a streamed turn runs one `next()` at a time (`private_turn.stepped`)."""
    source = iter(lines)
    while True:
        token = _PART.set(True)
        try:
            line = next(source)
        except StopIteration:
            return
        finally:
            _PART.reset(token)
        yield line


def _saved(req, events: Iterator[dict]) -> Iterator[dict]:  # noqa: ANN001
    """The reply's events; on the Ask box, the reply saved once before its last event, whole: every part's
    words and the one merged grounding, so a reopened turn shows what was streamed (tests/test_citation_after_heading.py)."""
    text, meta, grounding = "", {}, []
    for event in events:
        kind = event.get("type")
        if kind == "answer":
            text += str(event.get("delta") or "")
        elif kind == "answer_final":
            text = str(event.get("text") or "")
        elif kind == "meta":
            meta = event
        elif kind == "grounding":
            grounding = list(event.get("sentences") or [])
        elif kind == "done":
            _save(req, text, meta, grounding)
        yield event


def _save(req, text: str, meta: dict, grounding: list) -> None:  # noqa: ANN001
    from tessellate.api.chat_said import _save_ask_turn
    from tessellate.core import private_turn

    if not req.body.notes_only or not text.strip() or private_turn.active():
        return
    rows = [SimpleNamespace(id=r.get("id"), kind=r.get("kind"), kind_source=r.get("kind_source")) for r in meta.get("raw_results") or [] if isinstance(r, dict)]
    prepared = {"raw_results": rows, **{k: meta.get(k, d) for k, d in _SAVED_META.items()}}
    _save_ask_turn(req.session, _in_full(req), text.strip(), prepared, grounding, composed=bool(meta.get("composed")))


#: The meta keys a saved Ask turn keeps, with their defaults.
_SAVED_META = {"search_mode": "none", "when_phrase": "", "match_info": {}, "connected_ids": []}


def run(req, body, held, make, interactive) -> Iterator[str] | None:  # noqa: ANN001
    """The hook `chat_service.stream_lines` calls: None for a turn of one ask;
    else each part made a turn of its own (`make`, the route's
    `_stream_request`, under the held directives) and run (`interactive`)."""
    asked = parts(req)
    if not asked:
        return None

    def turn(part: str, carried: list[dict]) -> Iterator[str]:
        history = [*body.history, *(ChatTurn(**t) for t in carried)][-bounds.HISTORY_MAX_TURNS:]
        with chat_directives.scope(held):
            sub = make(body.model_copy(update={"question": part, "raw_question": None, "history": history}), req.session)
        sub.stop = req.stop
        return _stepped(interactive(sub))

    return (json.dumps(event) + "\n" for event in _saved(req, stream(asked, turn)))
