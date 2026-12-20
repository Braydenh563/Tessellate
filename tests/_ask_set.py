"""The fixed 200-question set the composer's answers are scored on (L-chat-936).

Forty seeded notes and 200 questions in eight ask types. A question is right when the lead of the answer
(its first line, 200 characters at most) holds the wanted span and none of the avoided ones; `^` means the
lead starts with it; `!none` means no note answers, so the answer is one short line that quotes nothing.
`>` asks a follow-up of the question above it, with the history the page sends. The clock is Saturday
19 December 2026, 09:00. `tests/test_ask_set_l936.py` holds the score as a floor that only rises.
"""

from __future__ import annotations

import json
import re
from datetime import datetime

NOW = datetime(2026, 12, 19, 9, 0)

NOTES = [
    "# Mid sem\n\nACC2100 mid sem exam is on 14 April at 2pm in the sports hall. It covers weeks 1 to 6. Bring a calculator.",
    "# ACC2100 unit outline\n\nLectures are on Mondays in lecture room S3. The lecturer is Dr Helen Marsh. Assessment: mid sem 30%, group assignment 20%, final exam 50%.",
    "# Lecture 5 accruals\n\nAccruals cover revenue earned but not yet received. Prepayments are the reverse.",
    "# Group assignment\n\nGroup assignment for ACC2100 is due 2 May. Meet in room B12 on Thursdays. My group is Priya, Tom and Wei.",
    "# Car insurance\n\nCar insurance renewed with NRMA for 1,140 a year. Excess is 700.",
    "# Karen\n\nKaren is my manager at the cafe. Karen asked me to send the roster by Friday. Ask Karen two weeks ahead for leave.",
    "# Cars I looked at\n\nThe Mazda 3 has 82,000 km and costs 14,500. The Corolla has 61,000 km and costs 16,900.",
    "# Gym\n\nGym membership is 18 a week at Anytime Fitness.",
    "# Japan trip\n\nFlying to Tokyo on 3 February with Jess. Flights cost 1,280 return with Qantas. Staying at the Sakura Hostel in Asakusa for 9 nights.",
    "# Jess's party\n\nJess's birthday party is on 16 January at 7pm at The Stables. Bring the speaker. Gift budget is 60.",
    "# Wifi\n\nThe wifi password is plumtree42. The router is in the hallway cupboard.",
    "# Job applications\n\nApplied to PwC on 3 December. Applied to Deloitte on 5 December. KPMG applications close on 15 January.",
    "# Golf\n\nMy handicap is 24. Played Northbridge on 12 December and shot 98. Lesson with Sam on 22 December at 4pm.",
    "# Dentist\n\nDentist appointment with Dr Patel on 8 January at 10:30am at Smile Clinic on King Street. Check-up costs 180.",
    "# Rent\n\nRent is 320 a week, paid to Ray White on Fridays. The lease ends on 30 June. Bond was 1,280.",
    "# Phone plan\n\nPhone plan is 45 a month with Telstra. 60 GB of data. Contract ends in August.",
    "# Cafe roster\n\nI work at Bean Scene on Tuesdays and Saturdays from 7am to 3pm. Pay is 29.50 an hour.",
    "# Mum's birthday\n\nMum's birthday is on 9 March. She wants the blue Le Creuset pot. Dinner booked at Luigi's at 6:30pm.",
    "# Passport\n\nMy passport expires on 14 July 2027. The passport number is PA4471902. It is in the top drawer of my desk.",
    "# Car service\n\nCar service is booked for 11 January at 8am at Ultra Tune in Chatswood. Last service cost 340. The mechanic is Dave.",
    "# Banana bread\n\nBanana bread needs 3 ripe bananas, 2 cups of flour and 1 cup of sugar. Bake at 180 degrees for 55 minutes.",
    "# Money owed\n\nTom owes me 50 for the concert tickets. I owe Priya 20 for lunch.",
    "# Reading list\n\nFinished Atomic Habits in November. Reading Dune now. Next is The Remains of the Day.",
    "# Final exam\n\nACC2100 final exam is on 18 June at 9am in the exhibition hall. It covers the whole unit. Worth 50%.",
    "# Tax return\n\nTax return is due 31 October. My accountant is Linda at H&R Block. Last year's refund was 860.",
    "# Bike\n\nBought the Trek bike from Cycle World for 950 on 2 November. The lock code is 4821.",
    "# Subscriptions\n\nNetflix is 17 a month. Spotify is 12 a month. iCloud is 4.50 a month.",
    "# Landlord\n\nThe property manager is Sarah at Ray White. Her number is 0412 555 019. Email her about repairs.",
    "# Vet\n\nMilo's vaccination is due on 20 February at Paws Vet. Milo is my cat. He weighs 5 kg.",
    "# Concert\n\nGang of Youths at the Enmore Theatre on 27 March at 8pm. Tickets cost 95 each. Going with Tom.",
    "# Internship\n\nSummer internship at Macquarie starts on 4 January. My supervisor is Daniel Cho. The office is at 50 Martin Place.",
    "# Inspection\n\nFlat inspection is on 6 January at 11am. Clean the oven first.",
    "# Running\n\nRan 5 km in 27 minutes on 10 December. Ran 5 km in 26 minutes on 17 December. Goal is 25 minutes.",
    "# STAT1070\n\nSTAT1070 tutorial is on Wednesdays at 3pm in room C204. The tutor is Ben. Quiz 3 is on 24 March.",
    "# Groceries\n\nMilk, eggs, oats, coffee beans and spinach.",
    "# Savings\n\nI have 6,200 in savings. Goal is 10,000 by December 2027.",
    "# Dad\n\nDad's flight lands on 23 December at 6:15pm at terminal 2. Flight QF128 from Hong Kong.",
    "# Library\n\nLibrary books are due back on 29 December. The fine is 50 cents a day.",
    "# Laptop\n\nBought the MacBook Air for 1,799 from JB Hi-Fi. Warranty ends on 5 March 2028. Serial number C02XK1.",
    "# Study group\n\nStudy group meets on Sundays at 2pm at Fisher Library. Wei books the room.",
]

#: `type: question | want | avoid`, one per line; `>` is a follow-up of the line above.
QUESTIONS = """
when: when is my mid sem | 14 April
when: when is the final exam | 18 June
when: when is the group assignment due | 2 May
when: when is jess's party | 16 January
when: when am I flying to tokyo | 3 February
when: when is my dentist appointment | 8 January
when: when does my lease end | 30 June
when: when is mum's birthday | 9 March
when: when does my passport expire | 14 July
when: when is the car service | 11 January
when: when is the tax return due | 31 October
when: when did I buy the bike | 2 November
when: when is milo's vaccination | 20 February
when: when is the concert | 27 March
when: when does my internship start | 4 January
when: when is the flat inspection | 6 January
when: when is quiz 3 | 24 March
when: when does dad land | 23 December
when: when are the library books due | 29 December
when: when does the laptop warranty end | 5 March 2028
when: when did I apply to pwc | 3 December
when: when do kpmg applications close | 15 January
when: when is my golf lesson | 22 December
when: what time is the mid sem | 2pm|2 pm
when: what time is jess's party | 7pm|7 pm
when: what time does dad land | 6:15
when: what time is the dentist | 10:30
when: when does the study group meet | Sunday
when: when is my physio appointment | !none
when: when is tom's birthday | !none
where: where is my mid sem | sports hall
where: where is the final exam | exhibition hall
where: where are my lectures | S3
where: where does my group meet | B12
where: where is jess's party | Stables
where: where am I staying in japan | Sakura
where: where is the dentist | Smile Clinic|King Street
where: where is the router | hallway cupboard
where: where is my passport | top drawer
where: where is the car service | Ultra Tune|Chatswood
where: where is the concert | Enmore
where: where is my internship | Macquarie|Martin Place
where: where is the stat1070 tutorial | C204
where: where does the study group meet | Fisher Library
where: where did I buy the bike | Cycle World
where: where did I buy the laptop | JB Hi-Fi
where: where is dinner for mum's birthday | Luigi
where: where do I work | Bean Scene
where: where is milo's vaccination | Paws Vet
where: which terminal does dad land at | terminal 2
where: where did I play golf | Northbridge
where: what room is the stat1070 tutorial in | C204
where: where is the office for my internship | Martin Place
where: where is my umbrella | !none
where: where does priya live | !none
amount: how much is my car insurance | 1,140
amount: how much is the excess | 700
amount: how much is the gym | 18
amount: how much is my rent | 320
amount: how much was the bond | 1,280
amount: how much is my phone plan | 45
amount: how much do I get paid an hour | 29.50
amount: how much did the flights cost | 1,280
amount: how much is the gift budget | 60
amount: how much is a check-up | 180
amount: how much did the last service cost | 340
amount: how much did the bike cost | 950
amount: how much is netflix | 17
amount: how much is spotify | 12
amount: how much are the concert tickets | 95
amount: how much does tom owe me | 50
amount: how much do I owe priya | 20
amount: how much do I have in savings | 6,200
amount: how much was the laptop | 1,799
amount: how much was my tax refund | 860
amount: how much is the mazda | 14,500
amount: how much is the corolla | 16,900
amount: how much does milo weigh | 5 kg
amount: how much flour for banana bread | 2 cups
amount: how many bananas do I need | 3
amount: how much data do I get | 60 GB
amount: what is my handicap | 24
amount: what is my savings goal | 10,000
amount: how much is my electricity bill | !none
amount: how much does karen earn | !none
who: who is my lecturer | Helen Marsh
who: who is my manager | Karen
who: who is in my group | Priya
who: who am I going to japan with | Jess
who: who is my dentist | Patel
who: who is my accountant | Linda
who: who is the property manager | Sarah
who: who is my supervisor | Daniel Cho
who: who is the mechanic | Dave
who: who am I going to the concert with | Tom
who: who owes me money | Tom
who: who do I owe money | Priya
who: who is the stat1070 tutor | Ben
who: who books the study room | Wei
who: who is my golf lesson with | Sam
who: who is milo | cat
who: who is karen | manager
who: who is my car insurance with | NRMA
who: who is my phone plan with | Telstra
who: who do I pay rent to | Ray White
who: who is daniel cho | supervisor
who: who is dr helen marsh | lecturer
who: which airline am I flying | Qantas
who: who is my dentist's receptionist | !none
who: who is my landlord's plumber | !none
yesno: did I apply to pwc | ^yes
yesno: did I apply to kpmg | ^no
yesno: did I apply to deloitte | ^yes
yesno: do I need a calculator for the mid sem | ^yes
yesno: is the mid sem in the sports hall | ^yes
yesno: is the final exam in the sports hall | ^no
yesno: is my rent 320 a week | ^yes
yesno: is jess's party on 16 january | ^yes
yesno: is the dentist on 9 january | ^no
yesno: does tom owe me money | ^yes
yesno: do I owe tom money | ^no
yesno: have I finished atomic habits | ^yes
yesno: have I finished dune | ^no
yesno: is milo a dog | ^no
yesno: is milo a cat | ^yes
yesno: is my passport expired | ^no
yesno: do I work on saturdays | ^yes
yesno: do I work on mondays | ^no
yesno: is karen my manager | ^yes
yesno: is the concert at the enmore | ^yes
yesno: am I going to japan with tom | ^no
yesno: is netflix more than spotify | ^yes
yesno: is the group assignment due before the mid sem | ^no
yesno: is the mid sem before the final exam | ^yes
yesno: do I have a lesson with sam | ^yes
compare: which is cheaper, the mazda or the corolla | Mazda
compare: which car has fewer km | Corolla
compare: which costs more, netflix or spotify | Netflix
compare: which is first, the mid sem or the final exam | mid sem
compare: which is worth more, the mid sem or the final exam | final
compare: which is sooner, the dentist or the car service | dentist
compare: which is cheaper, netflix or icloud | iCloud
compare: what is my cheapest subscription | iCloud
compare: which was my faster run | 26|17 December
compare: which comes first, jess's party or the japan trip | party
compare: which is more expensive, the bike or the laptop | laptop|MacBook
compare: which is later, the concert or mum's birthday | concert
compare: who owes more, tom or me | Tom
compare: which exam is in june | final
compare: which is due first, the tax return or the library books | library
what: what is the wifi password | plumtree42
what: what is my passport number | PA4471902
what: what is the bike lock code | 4821
what: what does the mid sem cover | weeks 1 to 6
what: what should I bring to the mid sem | calculator
what: what should I bring to jess's party | speaker
what: what does mum want for her birthday | Le Creuset
what: what am I reading now | Dune
what: what is next on my reading list | Remains of the Day
what: what did karen ask me to do | roster
what: what temperature for banana bread | 180
what: how long do I bake banana bread | 55 minutes
what: what is dad's flight number | QF128
what: what is on my groceries list | milk
what: what is my running goal | 25 minutes
what: what should I do before the inspection | oven
what: how many nights am I staying in japan | 9
what: what is the laptop serial number | C02XK1
what: what is the gym door code | !none
what: when is the stat1070 final | !none
follow: when is my mid sem | 14 April
follow: > what room? | sports hall
follow: > what time? | 2pm|2 pm
follow: > what does it cover | weeks 1 to 6
follow: > what should I bring | calculator
follow: how much is my car insurance | 1,140
follow: > how much is that a month | 95
follow: > who is it with | NRMA
follow: > and the excess? | 700
follow: when is jess's party | 16 January
follow: > where is it | Stables
follow: > what time | 7pm|7 pm
follow: > what should I bring | speaker
follow: when is my dentist appointment | 8 January
follow: > who with | Patel
follow: > how much will it cost | 180
follow: > where is it | Smile Clinic|King Street
follow: when am I flying to tokyo | 3 February
follow: > who with | Jess
follow: > how much were the flights | 1,280
follow: > where am I staying | Sakura
follow: > for how long | 9 nights
follow: how much is my rent | 320
follow: > who do I pay | Ray White
follow: > when does the lease end | 30 June
follow: > how much is that a year | 16,640
follow: when is the concert | 27 March
follow: > where is it | Enmore
follow: > who am I going with | Tom
follow: > how much were the tickets | 95
""".strip().splitlines()

_NO_ANSWER_MARKS = ("“", "](#/notes/")


def questions() -> list[dict]:
    rows = []
    for line in QUESTIONS:
        kind, rest = line.split(": ", 1)
        ask, want, *avoid = [part.strip() for part in rest.split(" | ")]
        rows.append({"kind": kind, "ask": ask.removeprefix("> "), "follows": ask.startswith(">"), "want": want.split("|"), "avoid": avoid[0].split("|") if avoid else []})
    return rows


def lead(text: str) -> str:
    return (text or "").strip().split("\n", 1)[0][:200]


def right(row: dict, text: str) -> bool:
    """Whether `text` answers `row`: the wanted span leads, and nothing avoided does."""
    led = lead(text).lower()
    if row["want"] == ["!none"]:
        return bool(led) and "\n" not in text.strip() and len(text.strip()) <= 200 and not any(mark in text for mark in _NO_ANSWER_MARKS)
    if any(a.lower() in led for a in row["avoid"]):
        return False
    return any(re.match(rf"\W*{re.escape(w[1:].lower())}\b", led) if w.startswith("^") else w.lower() in led for w in row["want"])


def _ask(client, question: str, history: list[dict]) -> dict:
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    text = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    meta = next((e for e in events if e.get("type") == "meta"), {})
    titles = [re.split(r"[:.!?]", str(r.get("title") or r.get("content") or "")[:60].rstrip("…"))[0].strip() for r in meta.get("raw_results") or []]
    return {"text": text, "frame": next((e["frame"] for e in events if e.get("type") == "frame"), None), "objects": [t for t in titles if t][:5]}


def run(client, session) -> list[dict]:
    """Every question asked of the seeded notebook, model off: each row with its `text` and `right`."""
    from tessellate.entry import manager

    for note in NOTES:
        manager.create_entry(session, note)
    session.commit()
    history: list[dict] = []
    out = []
    for row in questions():
        if not row["follows"]:
            history = []
        got = _ask(client, row["ask"], history[-4:])
        history.append({"question": row["ask"], "answer": got["text"], **({"frame": got["frame"]} if got["frame"] else {}), **({"objects": got["objects"]} if got["objects"] else {})})
        out.append({**row, "text": got["text"], "right": right(row, got["text"])})
    return out


def scores(rows: list[dict]) -> dict[str, tuple[int, int]]:
    kinds: dict[str, tuple[int, int]] = {}
    for row in rows:
        good, total = kinds.get(row["kind"], (0, 0))
        kinds[row["kind"]] = (good + row["right"], total + 1)
    return kinds
