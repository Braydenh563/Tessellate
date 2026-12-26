"""How an answer says it read a misspelt question (Brief 90, INBOX 837).

The owner: a repaired question should get an answer "with response
variations". An answer to "hwo do I use live captions" opens by saying how it
was read, in words that change: never the ones the answer before it opened
with, and never the last acknowledgement the conversation made, so two
repaired questions in a row do not hear the same sentence twice.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator

#: What an acknowledgement opens with, per voice; the repaired question
#: follows in quotes, then `END`. Every variant is a fixed phrase
#: (`PHRASES`), so the answer's trace still says where each word came from.
STARTS: dict[str, list[str]] = {
    "natural": [
        "Reading that as “",
        "I took that to mean “",
        "Going with “",
        "Assuming you meant “",
        "I read that as “",
        "Taking that as “",
        "Sounds like you are asking “",
        "My reading of that is “",
    ],
    "professional": [
        "Interpreting the question as “",
        "Understood as “",
        "Read as “",
        "Taking the question to be “",
        "Treating this as “",
        "The question is taken as “",
    ],
}

#: Closes the quoted reading and leaves a gap before the answer.
END = "”.\n\n"

#: The phrases, keyed for `composer.PHRASES`.
PHRASES: dict[str, str] = {"reading_end": END}
for _voice, _starts in STARTS.items():
    for _n, _start in enumerate(_starts, 1):
        PHRASES[f"reading_{_voice}_{_n}"] = _start


def last_used(history: list[dict], voice: str) -> str | None:
    """The start the most recent acknowledged answer in `history` opened
    with, or None."""
    for turn in reversed(history or []):
        answer = str(turn.get("answer") or "")
        for start in STARTS[voice]:
            if answer.startswith(start):
                return start
    return None


def acknowledge(repaired: str, *, voice: str, seed: str, history: list[dict] | None = None, previous: str = "") -> list[tuple]:
    """The parts that open an answer to a question read as `repaired`:
    template, the reading, template. The start is chosen by `seed` (the
    question and the chat's salt, so the same question in the same chat is
    always worded the same), leaving out the one the answer before opened
    with and the last one used in the conversation, while another is left."""
    voice = voice if voice in STARTS else "natural"
    recent = last_used(history or [], voice)
    usable = [v for v in STARTS[voice] if v != recent and not (previous and previous.startswith(v))] or [
        v for v in STARTS[voice] if v != recent
    ]
    digest = hashlib.sha1(f"ack:{seed}".encode()).digest()
    start = usable[digest[0] % len(usable)]
    return [("template", start), ("reading", reading_of(repaired)), ("template", END)]


def reading_of(repaired: str) -> str:
    """The repaired question as quoted: without its closing stop."""
    text = repaired.strip()
    while text and (text[-1] in "?.!" or text[-1].isspace()):
        text = text[:-1]
    return text


# --- a whole turn's lines (L-chat-3247) -------------------------------------------

_EVERY = tuple(start for starts in STARTS.values() for start in starts)
_LONGEST = max(map(len, _EVERY))


def _with_chip(offer: dict | None, chip: str) -> dict:
    mine = {"kind": "ask", "label": "", "asks": [chip]}
    if not isinstance(offer, dict):
        return mine
    if offer.get("kind") == "ask":
        return {**offer, "asks": [chip, *(offer.get("asks") or [])][:4]}
    return {**offer, "also": [*(offer.get("also") or []), mine]}


def _event(raw: str) -> dict:
    try:
        event = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return event if isinstance(event, dict) else {}


def _says_it_itself(meta: dict) -> bool:
    """A model's own words, and an act's card, which shows what it will change."""
    return not meta.get("composed") and meta.get("search_mode") != "stats"


def _may_open(held: str) -> bool:
    """Whether what has come of an answer may still turn out to say its own reading."""
    return len(held) < _LONGEST and any(start.startswith(held) for start in _EVERY)


def opened(lines: Iterable[str], line: str, typed: str, chip: str, history: list[dict]) -> Iterator[str]:
    """A turn's NDJSON lines, its answer opened by how the question was read (`line`, from `typed`) when the app wrote
    it, and `chip`, which asks again as typed, among its offers. An answer that says its own reading is left as it is;
    a model's words are its own, with the chip."""
    lead: str | None = "".join(text for _, text in acknowledge(line, voice="natural", seed=typed.lower(), history=history))
    held, offered = "", False
    for raw in lines:
        event = _event(raw)
        kind = event.get("type")
        if kind == "meta":
            lead = None if _says_it_itself(event) else lead
        elif kind == "answer" and lead is not None:
            held += event.get("delta") or ""
            if _may_open(held):
                continue
            raw, lead = json.dumps({**event, "delta": held if held.startswith(_EVERY) else lead + held}) + "\n", None
        elif kind == "offer":
            raw, offered = json.dumps({**event, "offer": _with_chip(event.get("offer"), chip)}) + "\n", True
        elif kind == "done":
            if lead is not None and held:
                yield json.dumps({"type": "answer", "delta": lead + held}) + "\n"
            yield from () if offered else (json.dumps({"type": "offer", "offer": _with_chip(None, chip)}) + "\n",)
        yield raw
