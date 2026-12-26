"""The words of a turn answered without a model because the person chose that (L-chat-3651).

The composer's lines about itself were written for a notebook with no model:
"Connect a model in Settings, Models", "No model is connected". To someone who
has one connected and picked "Composer, no model" those are false and send them
to the wrong place. They are said here in the terms of the choice, once, for
every line the composer has or gains. A turn that read notes is left alone: its
sentences are the notes' own.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator

#: Said before a blocking `/chat` answer, where the off and busy causes go.
CHOSEN_CAUSE = "The composer is chosen, so this comes from your notes with no model."

_PICK = "ick a model in the Model menu"
_CHOSEN = (
    (re.compile(r"\b(W|w)ith(?:out a| no) model (?:connected|running)"), r"\1ith the composer chosen"),
    (re.compile(r"\bNo model running"), "No model in use"),
    (re.compile(r"\bC(?:onnect a model|onnect one)(?: in Settings, Models)?"), f"P{_PICK}"),
    (re.compile(r"\bc(?:onnect a model|onnect one)(?: in Settings, Models)?"), f"p{_PICK}"),
)


def say(text: str) -> str:
    """`text` as it reads when a model is there and was not chosen."""
    for pattern, words in _CHOSEN:
        text = pattern.sub(words, text)
    return text


def lines(chosen: bool, events: Iterable[str]) -> Iterator[str]:
    """The turn's NDJSON lines, its answer said in those terms when it read no note."""
    read_notes = False
    for line in events:
        if chosen and ('"meta"' in line or '"answer"' in line):
            event = json.loads(line)
            if event.get("type") == "meta":
                read_notes = bool(event.get("raw_results"))
            elif event.get("type") == "answer" and not read_notes and (said := say(event.get("delta") or "")) != event.get("delta"):
                line = json.dumps({**event, "delta": said}, ensure_ascii=False) + "\n"
        yield line
