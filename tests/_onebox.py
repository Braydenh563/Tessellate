"""One box answers either kind (L-general-3110): the notebook, the questions and the score.

`fixtures/onebox_questions.json` holds 72 questions in two halves of the same mix (the notebook, the app, both at
once, neither, follow-ons, typos). The `open` half was read while the reader was built; the `held` half was only run
at the end. A question passes when its answer holds every `want`, none of `never`, and is not a refusal."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tessellate.entry import manager

QUESTIONS = json.loads((Path(__file__).parent / "fixtures" / "onebox_questions.json").read_text(encoding="utf-8"))

#: Several share a word with the app on purpose: "model", "backup", "shed safe", "quote".
NOTES = (
    ("Dentist", "Dentist check-up on Friday 7 August at 2pm with Dr Okafor. Bring the old X-rays."),
    ("Kitchen", "The kitchen budget is £4,200. The worktop quote came to £1,150."),
    ("Sourdough", "Feed the starter twice a day. Bake the sourdough at 230C for 40 minutes."),
    ("Mum's birthday", "Mum's birthday is 14 September. She would like a gardening book."),
    ("Book club", "Book club meets on Thursday 6 August at the library. We are reading Piranesi."),
    ("Car", "The car is due a service in October. The garage is called Harlow Motors."),
    ("Model railway", "The railway locomotive is a Hornby 0-6-0 model. The track gauge is OO."),
    ("Kyoto trip", "Flight to Osaka on 3 October. The hotel in Kyoto is Hotel Kanra. The Kyoto trip budget is £2,600."),
    ("Physics revision", "The physics exam is on 20 August. Revise thermodynamics first, then optics."),
    ("Backup generator", "The backup generator in the shed takes 5 litres of petrol."),
    ("Shopping list", "- oat milk\n- rye bread\n- lentils"),
    ("Priya", "Priya moved to Leeds in June. Her new job is at the hospital."),
)
#: A sentence that sends the person to the other box, or says nothing was found.
REFUSED = re.compile(
    r"I only know Tessellate's own help|ask (?:it|that|this) in Chat|Chat answers it from your notes|I can't do that one|general knowledge"
    r"|I don't have help on that|I found nothing|I couldn't find|(?:nothing|none) (?:in|of|about) (?:your|these|my) notes|no notes? (?:mention|match)",
    re.I,
)


def seed(session) -> None:
    for title, body in NOTES:
        manager.create_entry(session, f"# {title}\n\n{body}", category_name="Notes")
    session.commit()


def _events(client, path: str, body: dict) -> list[dict]:
    with client.stream("POST", path, json=body) as response:
        assert response.status_code == 200, response.read()
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def chat(client, question: str, history: list[dict] | None = None, **extra) -> dict:
    """One turn of Chat (or the Ask box with `notes_only`), with the turn as the page would echo it back."""
    events = _events(client, "/chat/stream", {"question": question, "history": history or [], **extra})
    text = "".join(e["delta"] for e in events if e["type"] == "answer")
    source = next((e for e in reversed(events) if e["type"] == "source"), {})
    turn = {"question": question, "answer": text or "-", **({"used": source["used"]} if source else {})}
    for e in events:
        if e["type"] == "frame":
            turn["frame"] = e["frame"]
    return {"text": text, "used": source.get("used"), "source": source, "events": events, "history": [*(history or []), turn]}


def guide(client, question: str, history: list[dict] | None = None, **extra) -> dict:
    """One turn of the Guide's own box."""
    events = _events(client, "/help/ask/stream", {"question": question, "history": history or [], **extra})
    done = events[-1]
    text = done.get("content") or "".join(e.get("text", "") for e in events if e["type"] == "delta")
    source = done.get("source") or {}
    turns = [{"role": "user", "content": question}, {"role": "assistant", "content": text[:1900] or "-", **({"used": source["used"]} if source else {})}]
    return {"text": text, "used": source.get("used"), "source": source, "events": events, "history": [*(history or []), *turns]}


def ask(client, row: dict, surface) -> dict:
    before = surface(client, row["after"])["history"] if row.get("after") else None
    return surface(client, row["ask"], before)


def right(row: dict, text: str) -> bool:
    if row.get("never") and re.search(row["never"], text, re.I):
        return False
    if row["kind"] == "neither":
        quoted = any(line in text for _, body in NOTES for line in re.split(r"(?<=\.) ", body))
        return bool(re.search(row["want"][0], text, re.I)) and not quoted
    #: The words of the refusal count only when nothing was answered beside them.
    return all(re.search(want, text, re.I) for want in row["want"]) and not REFUSED.search(text)
