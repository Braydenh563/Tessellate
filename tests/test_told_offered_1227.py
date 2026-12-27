"""An offer is about the jobs it names, and a yes reaches no other (the review of the told jobs, 2026-12-27).

Each row is what is on the list, what is told, the jobs the answer offers, the reply, and the jobs that reply ticks. A job
is a tick box line, or a reminder ("R:"). The database is read after the telling and after the reply."""

from __future__ import annotations

import json
import re

import pytest

from tessellate.core.database import Entry, Reminder
from tessellate.entry import manager

LAWN = ["mow the lawn and trim the hedges", "mow the lawn at Nans"]
CAT = ["feed the cat and clean the tray", "feed the cat next door"]
BILLS = ["R:pay the electricity bill", "R:pay the water bill"]
MILKS = ["buy oat milk", "buy almond milk"]
BUDGET = ["P:I promised Priya I'd send the budget on Friday."]
PLUMBER = ["R:the plumber is coming to fix the sink"]
BOTH = ["pay the electricity bill", "pay the water bill"]

#: (the list, said, offered, reply, ticked)
TABLE = [
    (LAWN, "I mowed the lawn", ["mow the lawn at Nans"], "yes", ["mow the lawn at Nans"]),
    (LAWN, "I mowed the lawn", ["mow the lawn at Nans"], "Mark it done", ["mow the lawn at Nans"]),
    (CAT, "I fed the cat", ["feed the cat next door"], "yes", ["feed the cat next door"]),
    (CAT, "I fed the cat", ["feed the cat next door"], "Mark it done", ["feed the cat next door"]),
    (["water the plants and feed the fish", "water the plants at work"], "I watered the plants", ["water the plants at work"], "yes", ["water the plants at work"]),
    (["wash the car and check the tyres", "wash the car for Mum"], "I washed the car", ["wash the car for Mum"], "yes", ["wash the car for Mum"]),
    (BILLS, "I paid the bill", BOTH, "the water one", ["pay the water bill"]),
    (BILLS, "I paid the bill", BOTH, "the second one", ["pay the water bill"]),
    (BILLS, "I paid the bill", BOTH, "no", []),
    (BILLS, "I paid the bills", BOTH, "the first one", ["pay the electricity bill"]),
    (BILLS, "I paid the water and electricity bills", BOTH, "yes", BOTH),
    (BILLS, "I paid the water and electricity bills", BOTH, "only the second", ["pay the electricity bill"]),
    (["paint the front door"], "I painted the door", ["paint the front door"], "yes", ["paint the front door"]),
    (["oil the back gate"], "I oiled the gate", ["oil the back gate"], "yes", ["oil the back gate"]),
    (["R:pay the water bill"], "paid bill", ["pay the water bill"], "yes", ["pay the water bill"]),
    (["R:pay the water bill"], "I paid the water", ["pay the water bill"], "yes", ["pay the water bill"]),
    (["R:pay the electricity bill"], "I paid the electricity", ["pay the electricity bill"], "yes", ["pay the electricity bill"]),
    (["R:pay the gas bill"], "I paid the gas", ["pay the gas bill"], "no", []),
    (["book the boiler service"], "I booked the service", ["book the boiler service"], "yes", ["book the boiler service"]),
    (["call the letting agent"], "I called the agent", ["call the letting agent"], "yes", ["call the letting agent"]),
    (["buy oat milk"], "milk done", [], "yes", []),
    (["buy brown bread"], "I bought bread", [], "yes", []),
    (["buy oat milk", "buy milk"], "milk done", ["buy milk"], "yes", ["buy milk"]),
    (MILKS, "milk done", MILKS, "the second one", ["buy almond milk"]),
    (MILKS, "milk done", MILKS, "no", []),
    (BUDGET, "I messaged Priya", [], "yes", []),
    (BUDGET, "I emailed Priya", [], "yes", []),
    (BUDGET, "I called Priya", [], "yes", []),
    (BUDGET, "I sent Priya the budget", ["Send the budget"], "yes", ["Send the budget"]),
    (["pick up Dad's prescription"], "I picked up my prescription", [], "yes", []),
    (["return Sam's ladder"], "I returned my ladder", [], "yes", []),
    (["renew Jo's passport"], "I renewed my passport", [], "yes", []),
    (["Pick up Dad's prescription"], "I picked up Dad's prescription", ["Pick up Dad's prescription"], "yes", ["Pick up Dad's prescription"]),
    (PLUMBER, "the plumber came", ["the plumber is coming to fix the sink"], "yes", ["the plumber is coming to fix the sink"]),
    (PLUMBER, "the plumber has arrived", ["the plumber is coming to fix the sink"], "no", []),
    (["call the plumber"], "the plumber came", [], "no", []),
]


@pytest.mark.parametrize(("jobs", "said", "offered", "reply", "ticked"), TABLE, ids=[f"{row[1]}-{row[3]}-{n}" for n, row in enumerate(TABLE)])
def test_a_yes_reaches_what_was_offered(client, session, monkeypatch, jobs, said, offered, reply, ticked):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    texts = []
    for job in jobs:
        if job.startswith("R:"):
            client.post("/reminders", json={"text": job[2:], "due_at": "2099-01-04T09:00:00"})
        elif job.startswith("P:"):
            manager.create_entry(session, job[2:])
        else:
            texts.append(f"- [ ] {job}")
    for line in texts:
        manager.create_entry(session, line)
    session.commit()
    turns: list[dict] = []

    def say(question: str) -> str:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": turns}) as sent:
            events = [json.loads(line) for line in sent.iter_lines() if line]
        answer = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        turns.append({"question": question, "answer": answer})
        return answer

    def done() -> set[str]:
        from tessellate.ai import promises

        session.expire_all()
        lines = {m for e in session.query(Entry).filter(Entry.is_deleted.is_(False)) for m in re.findall(r"^- \[x\] (.+)$", e.content, re.M)}
        kept = {p.what for p in promises.ledger(session).promises if p.closed}
        return lines | kept | {r.text for r in session.query(Reminder).filter(Reminder.done.is_(True))}

    answer = say(said)
    assert done() == set(), answer
    names = [name.rstrip(".") for name in re.findall(r"“([^“”]+)”", answer)] if re.search(r"(?:done|off your list)\?$", answer) else []
    assert sorted(names) == sorted(offered), answer
    then = say(reply)
    assert done() == set(ticked), (answer, then)
