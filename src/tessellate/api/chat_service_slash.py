"""Split out of `chat_service.py` so that file stays under its size line: a typed slash command's exact lines, answered before any search.

Moved whole, behaviour unchanged. `chat_service` re-imports both names, so
`chat_service._slash_lines` still resolves for callers and patches there.
"""
from __future__ import annotations

import logging

from tessellate.ai import slash, slash_chain
from tessellate.api.chat_request import _composed, _StreamRequest
from tessellate.api.chat_said import _composed_lines, _slash_chart, reply_panel
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.logbuffer import safe_value


def _guarded_slash_lines(req: _StreamRequest) -> list[str] | None:
    """`_slash_lines`, but a command that raises is no 500: the turn carries
    on as an ordinary one. The log names the failure's class through
    `safe_value`, never the exception's text or the question, which can quote
    the person's notes."""
    try:
        return _slash_lines(req)
    except Exception as exc:  # noqa: BLE001  # an unforeseen command failure is an ordinary turn
        logging.getLogger("tessellate.chat").warning(
            "chat: slash command failed (%s); answering as an ordinary turn", safe_value(type(exc).__name__, 60),
        )
        return None


def _joined_lines(req: _StreamRequest, question: str, now) -> list[str] | None:
    """Several commands in one question, or one with other readings, said and offered (L-chat-1111)."""
    joined = slash_chain.answer(req.session, question, now)
    if joined is None:
        return None
    said, others = joined
    offer = [{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": others}}] if others else []
    return _composed_lines(req, [{"type": "answer", "delta": said}, *offer])


def _slash_lines(req: _StreamRequest) -> list[str] | None:
    """**A slash command answers exactly, before any search** (O6,
    `ai/slash.py`): the stream's lines for a typed `/command`, or for an
    ordinary sentence that asks for one when no model answers ("which notes
    have no tags"); None otherwise, and for a skill's run."""
    if req.skill:
        return None
    typed_only = req.ollama.is_running() and not _composed(req, True)
    now = user_now(deps.get_config()).replace(tzinfo=None)
    question = req.body.question or ""
    joined = None if typed_only or slash.parse(question) else _joined_lines(req, question, now)
    if joined is not None:
        return joined
    said = slash.answer(req.session, question, now, typed_only=typed_only)
    if said is None:
        return None
    typed = slash.parse(question)
    return _composed_lines(req, [{"type": "answer", "delta": said}, *(_typed_extras(req, typed, question, now) if typed else [])])


def _typed_extras(req: _StreamRequest, typed: tuple[str, str], question: str, now) -> list[dict]:
    """What a typed command carries under its words: its chart, its timeline strip, the lines to tap, its panel."""
    events = []
    drawn = _slash_chart(req.session, typed[0])
    if drawn is not None:
        events.append({"type": "chart", "chart": drawn})
    strip = slash.timeline(req.session, typed[0], typed[1], now)
    if strip is not None:
        events.append(strip)
    if asks := slash.chips(req.session, question, now):
        events.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}})
    panel = reply_panel(typed[0], typed[1])
    return events + ([panel] if panel else [])
