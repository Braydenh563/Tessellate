"""The card a multi-step turn draws of itself: one row per round (split from `agent_policy`).

A row says what the round did, and whether it did it. Every row used to end "done": a private note that was
refused, a tool that does not exist and a change still waiting on its card all wore the same tick (audit
2026-12-22, b1 harness), so `RoundLog` keeps what each call came to and `_TurnCard.end_calls` says it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tessellate.ai.agent_policy import _ROW_ICON, TURN_ROW_RUNNING

_ROW_CHARS = 120
_TITLE_CHARS = 60


@dataclass(slots=True)
class RoundLog:
    """What the calls of one round came to: the words of each row, and which of them failed or wait."""

    rows: list[str] = field(default_factory=list)
    worked: bool = False
    waiting: list[str] = field(default_factory=list)

    def note(self, event: dict) -> None:
        if event.get("type") == "confirm":
            self.waiting.append(str(event.get("label") or "a change"))
        elif event.get("type") == "tool" and event.get("label"):
            self.rows.append(_ROW_ICON.sub("", str(event["label"])).strip())
            self.worked = self.worked or event.get("ok") is not False

    def ending(self) -> tuple[str, str]:
        """The round's row and its state. One call that worked makes the round done: each failed call still
        has its own row."""
        rows = [*(r for r in self.rows if r), *(f"Waiting for you: {w}" for w in self.waiting)]
        text = ", ".join(dict.fromkeys(rows)) or "Used a tool"
        state = "waiting" if self.waiting else "failed" if self.rows and not self.worked else "done"
        return text[:1].upper() + text[1:], state


class _TurnCard:
    """**A plan card for every multi-step turn** (AGENT_SKILLS_REFORM H1).

    The tracker used to draw only for `make_plan` and skills, and a small model
    is never offered `make_plan`, so a turn that searched, read and answered
    showed tool rows and no sense of where it was. The card is drawn from the
    harness's own ledger when the second round starts (no model call): one row
    per round, the calls it made, ticked as it ends. It emits the same `plan`
    and `step` events a skill run does, marked `kind: "turn"`, so the client
    reuses `startPlan` and saves and replays it like any other card.
    """

    def __init__(self, question: str, enabled: bool):
        self.enabled = enabled
        title = " ".join(question.split())
        self.title = (
            title if len(title) <= _TITLE_CHARS else title[: _TITLE_CHARS - 1].rstrip() + "…"
        )
        self.rows: list[str] = []
        self.states: list[str] = []
        self.drawn = False
        self.open: int | None = None

    def start_round(self, called_any: bool) -> list[dict]:
        if not self.enabled or not called_any:
            return []
        events = []
        if not self.drawn:
            self.drawn = True
            events.append(
                {
                    "type": "plan",
                    "kind": "turn",
                    "skill": self.title,
                    "steps": list(self.rows),
                    "states": {str(i): {"state": state} for i, state in enumerate(self.states)},
                }
            )
        self.open = len(self.rows)
        events.append(self._step("running", TURN_ROW_RUNNING))
        return events

    def end_round(self, text: str, state: str = "done", reason: str | None = None) -> list[dict]:
        """Close this round's row. Before the card is drawn, only remembered."""
        if not self.enabled:
            return []
        text = text if len(text) <= _ROW_CHARS else text[: _ROW_CHARS - 1].rstrip() + "…"
        if not self.drawn:
            self.rows.append(text)
            self.states.append(state)
            return []
        index = len(self.rows) if self.open is None else self.open
        self.rows[index : index + 1] = [text]
        self.open = None
        event = self._step(state, text, index)
        if reason:
            event["reason"] = reason
        return [event]

    def end_calls(self, log: RoundLog) -> list[dict]:
        text, state = log.ending()
        return self.end_round(text, state)

    def _step(self, state: str, text: str, index: int | None = None) -> dict:
        index = self.open if index is None else index
        return {"type": "step", "kind": "turn", "index": index, "state": state, "text": text}


def logged(gen, log: RoundLog, round_number: int | None = None, name: str = ""):
    """Re-yield a `_dispatch_call` generator, noting what each call came to.

    Each tool row also carries its round and the name the model called, a
    refused one included, so an eval report can say what each round of a
    stalled step did rather than leave it to be inferred."""
    try:
        event = next(gen)
        while True:
            if event.get("type") == "tool" and round_number is not None:
                event.setdefault("round", round_number)
                event.setdefault("call", name)
            log.note(event)
            event = gen.send((yield event))
    except StopIteration as stop:
        return stop.value
