"""Eval for L-chat-719: does the composed answer take a match by meaning into account?

Fourteen questions over one notebook. Each question's right note shares no word with
it (the proxy embedder in `_meaning_proxy` puts them on one concept); a second
note shares a word with the question in its title and means something else.
`run(client)` asks every question through `/chat/stream` and measures:

- first_is_top: the answer's first cited source is the note nearest the question by meaning;
- no_records: the answer carries no records although a meaning match is in the notebook;
- top_dropped: the note nearest by meaning is not among the records the column ends with.
"""

from __future__ import annotations

import json

from tests import _meaning_proxy as proxy

#: (question, the note by meaning, the note by title word)
CASES = [
    ("how is my workout routine going", "Lifting log\nSquats at 100 kg for five reps, then the treadmill on Tuesday.", "Morning routine\nCoffee first, then the 8:10 bus to the office."),
    ("what is the car trouble", "Vehicle servicing\nThe sedan needs new tyres before winter, booked with Dave for 14 January.", "Trouble with the neighbours\nThe hedge dispute, a letter was sent on Friday."),
    ("when is my holiday booking", "Flights to Lisbon\nThe flight leaves on 3 March and the hotel is booked for a week.", "Booking system notes\nThe endpoint returns a 429 on bursts of requests."),
    ("what is the plan for my money worries", "Savings goal\nPut 200 pounds aside each month towards the deposit.", "Worries journal\nWrote about the move and slept badly on Sunday."),
    ("how is my dog training", "Vet visit\nBuster needs his booster in April and a new kennel mat.", "Training plan for the race\nLong run on Sunday, 18 km at an easy pace."),
    ("what should I cook for the party", "Recipes to try\nLentil stew with garlic and cumin for dinner, one pot.", "Party planning\nSend the invitations and book the hall for the 9th."),
    ("what is wrong with the heating schedule", "Boiler pressure\nThe pressure keeps dropping to 0.8 bar, ring the plumber about the radiator.", "Schedule for the week\nMonday dentist, Wednesday the library, Friday the bank."),
    ("when is my exam timetable", "Lecture schedule\nThe chemistry paper is on 12 June, revision starts in May.", "Timetable for the 42 bus\nEvery twenty minutes from the market square."),
]
#: Other shapes of ask over the same notes: a list, a recent, a terse one (the second search of INBOX 1911 h).
EXTRA = [
    ("list everything about my workout", 0),
    ("erm, recent notes about the vehicle ig", 1),
    ("anything on my vacation", 2),
    ("what upp with the savings", 3),
    ("show me the latest about the puppy", 4),
    ("my kitchen ideas", 5),
]
FILLERS = [
    "Shopping\nBuy oat milk, batteries and a birthday card.",
    "Garden\nThe fence panel by the shed is loose.",
    "Call Sam\nAsk about the tickets for Saturday.",
    "Ideas\nA newsletter about local bakeries.",
]


def seed(client) -> dict[str, int]:
    """The notebook: every case's two notes and the fillers. Returns `{content: id}`."""
    ids: dict[str, int] = {}
    for content in [c for _, a, b in CASES for c in (a, b)] + FILLERS:
        ids[content] = client.post("/entries", json={"content": content}).json()["id"]
    return ids


def top_by_meaning(question: str, ids: dict[str, int]) -> int:
    return ids[max(ids, key=lambda text: proxy.cosine(question, text))]


def ask(client, question: str) -> dict:
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    return events


def first_cited(events: dict) -> int | None:
    for event in events.get("grounding", []):
        for row in event.get("sentences") or []:
            if row.get("note_id") is not None:
                return row["note_id"]
    return None


def run(client) -> list[dict]:
    ids = seed(client)
    rows = []
    for question, right, _ in [*CASES, *((q, CASES[i][1], "") for q, i in EXTRA)]:
        events = ask(client, question)
        shown = [r["id"] for r in (events.get("meta") or [{}])[-1].get("raw_results", [])]  # the column as it ends
        rows.append({"question": question, "right": ids[right], "top": top_by_meaning(question, ids), "first": first_cited(events),
                     "records": shown, "text": "".join(e.get("delta", "") for e in events.get("answer", []))})
    return rows


def summary(rows: list[dict]) -> dict:
    return {
        "asked": len(rows),
        "first_is_top": sum(1 for r in rows if r["first"] == r["top"]),
        "no_records": sum(1 for r in rows if not r["records"]),
        "top_dropped": sum(1 for r in rows if r["top"] not in r["records"]),
    }
