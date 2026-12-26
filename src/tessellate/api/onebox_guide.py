"""The Guide's box answers either kind (L-general-3110): the app's own help, or Chat's own turn for a question about the
notebook or one that asks for both. `api/onebox.py` is the half Chat's turn reads."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator

from tessellate.ai import app_howto, capability, guide_lead, help_chat, line_reading, question_source, setting_asks
from tessellate.ai.question_source import APP, BOTH, NOTES
from tessellate.api import chat_service, chat_service_parts, onebox
from tessellate.api.chat_request import ChatRequest, ChatTurn
from tessellate.core import deps


def guide(body, question: str, session, helped: Callable[[str], Iterator[dict]]) -> Iterator[dict]:  # noqa: ANN001
    """One turn of the Guide's box: the app's own help (`helped`), or Chat's turn for anything else."""
    if help_chat.social_reply(question) or (onebox.is_act(question) and not guide_lead.asks_notes(question)):
        yield from helped(question)
        return
    last = next((t for t in reversed(body.history) if t.role == "assistant"), None)
    before = next((t.content for t in reversed(body.history) if t.role == "user"), "")
    choice = question_source.choose(session, question, last.used if last else None, before, lean=APP)
    if _stays(choice, question) and not chat_service_parts.several(question):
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
    return {"used": used, "label": onebox.LABELS[used]}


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
    return ChatRequest(question=_SHOW.sub("list ", question, count=1) if onebox.is_act(question) else question, history=turns, use_tools=False)


def _chat_as_guide(body, question: str, session) -> Iterator[dict]:  # noqa: ANN001
    """Chat's own turn for `question`, as the Guide's events."""
    text, done, asks = "", {"badges": [], "sources": [], "system": None}, []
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
        elif kind in ("act", "confirm"):
            #: Chat asks for the yes: the one chip asks it there.
            asks, done["asks_to"] = [question], "chat"
        else:
            asks += _kept(kind, said, done)
    if asks:
        #: The chip that asks again as typed comes first, so the cut to four never takes it (`typed_line.said_once`).
        asks.sort(key=lambda one: not one.startswith(line_reading.AS_TYPED))
        done = {"asks_to": "guide", **done, "asks": list(dict.fromkeys(asks))[:4]}
    yield {"type": "done", **done, "content": text.strip()}


def _kept(kind: str | None, said: dict, done: dict) -> list[str]:
    """What the Guide's `done` keeps of one of Chat's events, and the questions that event suggests."""
    if kind == "meta":
        done["composed"] = bool(said.get("composed")) or not said.get("answered_by")
        done["answered_by"] = None if done["composed"] else said["answered_by"]
    elif kind == "frame":
        done["frame"] = said.get("frame")
    elif kind == "source":
        done["source"] = {"used": said["used"], "label": said["label"]}
    elif kind == "offer":
        return _offered(said.get("offer"), done["badges"])
    return (said.get("next") or []) if kind == "grounding" else []


def _offered(offer: dict | None, badges: list[dict]) -> list[str]:
    """The questions in an offer; its places become the Guide's own chips."""
    out: list[str] = []
    for one in [offer or {}, *((offer or {}).get("also") or [])]:
        out += one.get("asks") or []
        if badge := app_howto.badge(one):
            badges.append(badge)
    return out
