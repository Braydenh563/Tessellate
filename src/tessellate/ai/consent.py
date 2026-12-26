"""Consent for every act (the owner, 2026-11-10: "any and all actions need the
user's consent"): a typed yes or no to the card that waits.

Every act the composer or the model proposes is a card with Confirm and Cancel
and changes nothing until one is pressed or the person types their consent in
any wording. The server keeps no conversation, so the page says which card is
open: the turn before carries `pending_act` (its label) and `pending_id`
(`ChatTurn`), only while the card waits and only on the last assistant turn.
What a yes runs is what the server parked under that id when the card was
drawn (`consent_store`), never steps or arguments the page sends back. A reply
applies to that one card and no other; with nothing waiting these words are not
read here at all ("yes" is then an offer's answer, `composer_offers`).
`api/chat_agent.consent_events` does the running.
"""

from __future__ import annotations

from tessellate.ai import card_amend, consent_store
from tessellate.ai.yes_no import says

def _handoff_label(payload: dict) -> str:
    """What the page's "Run the skill" or "Run the plan" card is called (the label a typed reply names)."""
    if payload["type"] == "run_skill":
        return f"Run the skill “{payload.get('skill') or ''}”"
    return str(payload.get("goal") or "Run the plan")


def _attach_handoff(payload: dict) -> dict:
    label = _handoff_label(payload)
    return {**payload, "ask_label": label, "consent_id": consent_store.park({"label": label, "handoff": dict(payload)})}


def attach(payload: dict) -> dict:
    """`payload` as the page gets it: a card that waits (an act's, a parked
    tool call, or the page's own skill and plan card) is kept on the server and
    carries `consent_id`; `_say` (how the run is worded) stays on the server.
    Anything else passes unchanged."""
    if payload.get("type") in ("run_skill", "run_plan") and not payload.get("consented"):
        return _attach_handoff(payload)
    return _attach_card(payload)


def _attach_offer(payload: dict) -> dict:
    """A composed answer's note offer (Gather them, Track your lifts) keeps the note it would make on the
    server under `offer_id`: the next turn holds only the answer's words, which no longer have the
    notes' text, so a typed yes is taken up from here (`composer_offers.held`), never from the page."""
    support = payload.get("support")
    offer = support.get("offer") if isinstance(support, dict) else None
    if not isinstance(offer, dict) or offer.get("kind") != "note" or not offer.get("text"):
        return payload
    key = consent_store.park({"label": offer.get("label") or "", "offer": {"line": offer.get("line") or offer.get("label") or "", "text": str(offer["text"])}})
    return {**payload, "support": {**support, "offer": {**offer, "offer_id": key}}}


def _attach_card(payload: dict) -> dict:
    if payload.get("type") == "grounding":
        return _attach_offer(payload)
    if "_say" not in payload and payload.get("type") not in ("act", "confirm"):
        return payload
    out = dict(payload)
    say = out.pop("_say", None)
    if out.get("type") == "act" and out.get("steps") and not (out.get("done") or out.get("cancel") or out.get("settle")):
        out["consent_id"] = consent_store.park({"label": out.get("label") or "", "steps": out["steps"], "skipped": out.get("skipped") or [], "say": say})
    elif out.get("type") == "confirm" and out.get("name"):
        out["consent_id"] = consent_store.park({"label": out.get("label") or out["name"], "tool": {"name": out["name"], "arguments": out.get("arguments") or {}}})
    return out


def read(question: str, history: list[dict] | None) -> dict | None:
    """The reply to the card the last turn left waiting: `{verdict, label, id}` (and `only`,
    the places still ticked, when some were left out), or
    None when no card waits or the message is not a consent or a refusal. A
    consent only ever reaches the card of the last assistant turn."""
    last = (history or [{}])[-1] if history else {}
    label = str(last.get("pending_act") or "").strip()
    if not label or not str(last.get("answer") or "").strip():
        return None
    key = str(last.get("pending_id") or "")
    if (verdict := says(question)) is not None:
        only = last.get("pending_only")
        return {"verdict": verdict, "label": label, "id": key, **({} if only is None else {"only": only})}
    from tessellate.core import deps
    from tessellate.core.config import user_now

    due = card_amend.new_due(str(question or ""), key, user_now(deps.get_config()).replace(tzinfo=None))
    return None if due is None else {"verdict": "when", "label": label, "id": key, "due": due}
