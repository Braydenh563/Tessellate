"""The graded owner-ask corpus (L-chat-1104, slice 1 of L-chat-679): every ask the owner sent in INBOX
1906, 1908, 1911, 1917 and 1920 and the composer audits quoted, plus every starter chip `/chat/suggestions`
offers, asked model off of a 46-note notebook like the owner's (`_ask_set.NOTES` plus six of the owner's
own subjects: uni classes, golf spending, an extension, a gym routine, a follow-up, a uni friend).

The grading is `_ask_set.right`: the wanted span leads the answer, `!none` is one short line quoting no
note. A starter chip is right when its lead quotes or names a note and says none of the fallback lines.
`python -m tests._owner_asks` prints the exact share and every miss; `tests/test_owner_asks_1104.py`
holds it as a floor that only rises.
"""

from __future__ import annotations

from tessellate.ai import composer_ack
from tests import _ask_set

NOW = _ask_set.NOW

NOTES = _ask_set.NOTES + [
    "# IT subjects\n\nMy uni classes are INFO1110 on Tuesdays at 10am and COMP2123 on Thursdays at 1pm.",
    "# Golf spending\n\nSpent 240 on golf this year: 180 on clubs and 60 on balls.",
    "# Extension\n\nI got an extension for the ACC2100 group assignment. It is now due on 9 May.",
    "# Gym routine\n\nMonday is push day, Wednesday is pull day and Friday is legs.",
    "# Follow ups\n\nFollow up with the Deloitte recruiter next Monday about the graduate role.",
    "# Uni friend\n\nRan into Alex, a friend of a friend from uni, at Fisher Library on 4 December.",
]

#: `source: question | want | avoid`; `>` asks a follow-up of the line above. The source is the
#: INBOX item or audit row that quoted the ask, so a miss names where the owner met it.
ASKS = """
1908: uni classes | INFO1110|Tuesday
1920: golf notes | golf|handicap | IT subjects
1920: gym routine | push|Monday
1917: list all my documents | !none
1917: give me my top 3 most used documents | !none
1917: what was the last board I edited | !none
1917: can you order my documents in number of words from highest to lowest? | !none
1920: make flashcards on golf | handicap|golf
1920: did I get an extension? | ^yes|got an extension|9 May
1920: how much do I earn an hour? | 29.50
1920: how much have I spent on golf? | 240
1920: who is Sam? | lesson|golf
1920: who is Tom? | group|owes|concert
1920: where do I work | Bean Scene
1920: > and the pay? | 29.50
1911: hey! whatcha doing?? | !none
1911: what upp | !none
C-13: what's my best golf score | 98
C-13: what's my handicap now? | 24
C-13: do I need to follow up on anything? | Deloitte
C-13: what do I need to study for accounting | mid sem|weeks 1 to 6|accruals
C-13: anything on saturday? | Bean Scene|Saturday
C-13: when did I run into that uni friendf of a friend? | 4 December
F-14: i need to figure out what to study this week, what exams are coming up? | mid sem|14 April|quiz 3|final exam
F-14: actually never mind | !none
C-10: what are my job applications | PwC|Deloitte
C-10: > and the second one? | Deloitte
C-10: > which is newest? | Deloitte
""".strip().splitlines()

#: A starter's lead may not be one of these: each is the composer saying it has nothing.
_FALLBACKS = ("couldn't find", "could not find", "did not catch", "not sure i can", "i found no", "no notes", "nothing in your notes")


def asks() -> list[dict]:
    rows = []
    for line in ASKS:
        source, rest = line.split(": ", 1)
        ask, want, *avoid = [part.strip() for part in rest.split(" | ")]
        rows.append({"kind": source, "ask": ask.removeprefix("> "), "follows": ask.startswith(">"), "want": want.split("|"), "avoid": avoid[0].split("|") if avoid else []})
    return rows


def right(row: dict, text: str) -> bool:
    """`_ask_set.right`, except a none-answer may carry an app link under its line ("[Open Documents](#/docs)")."""
    if row["want"] == ["!none"]:
        return bool(_ask_set.lead(text)) and len(_ask_set.lead(text)) < 200 and not any(mark in text for mark in _ask_set._NO_ANSWER_MARKS)
    #: A misspelt ask opens with how it was read ("I took that to mean ..."); the answer is what comes after.
    return _ask_set.right(row, text.split(composer_ack.END, 1)[1] if composer_ack.last_used([{"answer": text}], "natural") else text)


def starter_right(text: str) -> bool:
    led = _ask_set.lead(text).lower()
    return bool(led) and not any(mark in led for mark in _FALLBACKS)


def run(client, session) -> list[dict]:
    """Every owner ask, then every starter chip, asked of the seeded notebook, model off."""
    from tessellate.entry import manager

    for note in NOTES:
        manager.create_entry(session, note)
    session.commit()
    out, history = [], []
    for row in asks():
        if not row["follows"]:
            history = []
        got = _ask_set._ask(client, row["ask"], history[-4:])
        history.append({"question": row["ask"], "answer": got["text"]})
        out.append({**row, "text": got["text"], "right": right(row, got["text"])})
    for chip in client.get("/chat/suggestions").json():
        got = _ask_set._ask(client, chip, [])
        out.append({"kind": "starter", "ask": chip, "text": got["text"], "right": starter_right(got["text"])})
    return out


def ask_one(client, session, ask: str) -> tuple[dict, str]:
    """One owner ask, asked after the asks it follows on from, over the same seeded notebook."""
    from tessellate.entry import manager

    for note in NOTES:
        manager.create_entry(session, note)
    session.commit()
    rows, history = asks(), []
    end = next(i for i, row in enumerate(rows) if row["ask"] == ask)
    start = max(i for i in range(end + 1) if not rows[i]["follows"])
    for row in rows[start:end + 1]:
        got = _ask_set._ask(client, row["ask"], history[-4:])
        history.append({"question": row["ask"], "answer": got["text"]})
    return rows[end], got["text"]


def report(rows: list[dict]) -> str:
    good = sum(row["right"] for row in rows)
    misses = [f"  {row['kind']}: {row['ask']} -> {row['text'].strip()[:110]!r}" for row in rows if not row["right"]]
    return "\n".join([f"{good} of {len(rows)} right ({good / max(len(rows), 1):.0%})", *misses])


if __name__ == "__main__":  # python -m tests._owner_asks
    import os
    import tempfile

    os.environ.setdefault("TESSELLATE_DATA_DIR", tempfile.mkdtemp(prefix="owner-asks-"))
    import pytest

    raise SystemExit(pytest.main(["-q", "-s", "-p", "no:cacheprovider", "tests/test_owner_asks_1104.py", "-k", "prints"]))
