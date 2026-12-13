"""A message of several asks, answered ask by ask (L-chat-632).

The owner, 2026-12-13: "can it also do multiple things like if I ask what are
my notebook statistics and can you show me the last 12 notes I wrote??".
Measured before this on the 1212 notebook: of six two-part messages, four were
answered on one part only ("show my reminders and list my goals" gave the
reminders), because each route takes the whole message and the composer's own
part-by-part answer (`composer._multi`) is reached only when no route did.

Now the message is split before any route reads it (`composer.asked_parts`:
"and", "also", "then", a comma or a question mark before an ask word), each
part runs as its own full turn, exactly as if asked alone, and the parts'
events are joined into one reply: each answer under the person's own words for
it in bold, in the order asked, then one merged sources, grounding and "why".
An act ("rename X and tag Y") is left to `two_acts`, which confirms the first
and offers the second; a skill, a slash command and a model turn are left whole.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator

from tessellate.ai import acts, chat_directives
from tessellate.ai.composer import MAX_PARTS, asked_parts, composer_long
from tessellate.core import deps
from tessellate.core.lazyre import lazy_compile
from tessellate.core.config import user_now

#: The verb of a part that would open a view, said as a listing instead.
_SHOW = lazy_compile(r"^(?:(?:can|could) you |please )?(?:show(?: me)?|open|go to|take me to|bring up|pull up) ", re.I)
#: Events said once for the whole reply, from the first part that has one.
_ONCE = frozenset({"offer", "held"})
#: Events joined across parts, rebuilt at the end, or dropped: a reply of several parts stays in Chat, so no part navigates away.
_JOINED = frozenset({"status", "meta", "answer", "answer_final", "grounding", "grounding_live", "why", "frame", "done", "thinking", "navigate"})


def parts(req) -> list[tuple[str, str]]:  # noqa: ANN001  # a _StreamRequest
    """`(said, asked)` for each ask of a plain no-model turn of two or more,
    else []. `asked` is what that part's turn is given: the person's words, or
    "list my reminders" for a "show my reminders" that would open the view,
    since a reply of several parts is read in Chat."""
    if req.skill or req.body.peek or req.ollama.is_running():
        return []
    question = str(req.question or "")
    if question.lstrip().startswith("/"):
        return []
    found = asked_parts(question)
    if len(found) < 2:
        return []
    now = user_now(deps.get_config())
    read = [acts.parse(part, now, req.history) for part in found]
    if any(_changes(act) for act in read):
        return []
    return [(part, _SHOW.sub("list ", part, count=1) if act else part) for part, act in zip(found, read)]


def _changes(act: dict | None) -> bool:
    """An act that changes the notebook; "show my reminders" only opens a view, so it is read as an ask."""
    return bool(act) and act.get("intent") != "navigate"


def _label(part: str) -> str:
    said = part.strip().rstrip("?.! ")
    return f"**{said[:1].upper()}{said[1:]}?**"


def _events(lines: Iterator[str]) -> list[dict]:
    out: list[dict] = []
    for line in lines:
        if isinstance(line, str) and line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def _text(events: list[dict]) -> str:
    """One part's answer: its deltas, or its final text when the server replaced them."""
    final = [e.get("text", "") for e in events if e.get("type") == "answer_final"]
    if final:
        return str(final[-1]).strip()
    return "".join(str(e.get("delta") or "") for e in events if e.get("type") == "answer").strip()


def _meta(metas: list[dict]) -> dict | None:
    if not metas:
        return None
    merged = dict(metas[0])
    seen: set = set()
    rows: list = []
    for meta in metas:
        for row in meta.get("raw_results") or []:
            key = row.get("id") if isinstance(row, dict) else id(row)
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


def _body(asked: list[str], answered: list[list[dict]]) -> dict:
    """The reply's text: each part's answer under the person's words for it, in order."""
    pieces = [f"{_label(part)}\n{_text(events) or 'I found nothing for that.'}" for part, events in zip(asked, answered)]
    if left := composer_long.left_line(len(asked) - len(answered)):
        pieces.append(left)
    return {"type": "answer", "delta": "\n\n".join(pieces)}


def _passed_on(kinds: list[dict]) -> list[dict]:
    """The parts' other events (a panel, a table, an offer) in order; status and offer once."""
    out: list[dict] = []
    once: set[str] = set()
    for event in kinds:
        kind = event.get("type")
        if kind in _JOINED or kind in once:
            continue
        if kind in _ONCE:
            once.add(kind)
        out.append(event)
    return out


def joined(asked: list[str], answered: list[list[dict]]) -> list[dict]:
    """The events of one reply made of each part's turn, in the order asked."""
    kinds = [e for events in answered for e in events]
    of = lambda kind: [e for e in kinds if e.get("type") == kind]  # noqa: E731
    out = [*of("status")[:1]]
    if meta := _meta(of("meta")):
        out.append(meta)
    out += [_body(asked, answered), *_passed_on(kinds), *of("frame")[-1:]]
    if grounding := _grounding(of("grounding")):
        out.append(grounding)
    if whys := [line for e in of("why") for line in e.get("lines") or []]:
        out.append({"type": "why", "lines": [{"at": 0, "text": f"Read the message as {len(asked)} asks, answered one by one."}, *whys]})
    return [*out, {"type": "done"}]


def run(req, body, held, make, interactive) -> Iterator[str] | None:  # noqa: ANN001
    """The hook `chat_service.stream_lines` calls: None for a turn of one ask;
    else each part made a turn of its own (`make`, the route's
    `_stream_request`, under the held directives) and run (`interactive`)."""
    asked = parts(req)
    if not asked:
        return None

    def turn(part: str) -> Iterator[str]:
        with chat_directives.scope(held):
            sub = make(body.model_copy(update={"question": part, "raw_question": None}), req.session)
        sub.stop = req.stop
        return interactive(sub)

    return lines(asked, turn)


def lines(asked: list[tuple[str, str]], turn: Callable[[str], Iterator[str]]) -> Iterator[str]:
    """The reply's NDJSON lines: each of the first `MAX_PARTS` asks run as its
    own turn (`turn`), then joined under the person's words for each."""
    answered = [_events(turn(part)) for _, part in asked[:MAX_PARTS]]
    for event in joined([said for said, _ in asked], answered):
        yield json.dumps(event) + "\n"
