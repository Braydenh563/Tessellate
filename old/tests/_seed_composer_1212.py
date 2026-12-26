"""The composer audit 2026-12-12 notebook, as its findings quote it (LEDGER
L-chat-481 to 487): title-less notes that open on a label ("Kyoto: ...",
"Jonas: ..."), plain first-line titles ("Standup notes", "Todo"), two runs, a
lift log, a recipe and a goals list with their own sections, a meeting with
Decisions and Actions, a decision later reversed, two rents and two budgets.
The clock is fixed at Saturday 12 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

NOW = datetime(2026, 12, 12, 10, 0)

#: (made, category, tags, content)
NOTES = [
 ("2026-10-05T10:00","Travel",["japan"],"Kyoto: Fushimi Inari at sunrise, Arashiyama bamboo grove, tea ceremony in Gion"),
 ("2026-09-15T10:00","Travel",["japan"],"Japan trip: Tokyo 4 nights, Kyoto 3 nights, Osaka 2 nights. Flights booked for 10 March."),
 ("2026-11-20T10:00","Health",["gym"],"New deadlift PR today: 110kg. Felt strong."),
 ("2026-11-01T10:00","Health",["gym"],"Gym maxes: squat 80kg, bench 60kg, deadlift 110kg."),
 ("2026-10-10T10:00","People",["jonas"],"Jonas: climbs at the Northside gym on Thursdays, works in logistics and is moving to Berlin in June."),
 ("2026-09-01T10:00","Books",["books"],"To read: Atomic Habits, Deep Work, The Overstory."),
 ("2026-09-02T10:00","Social",["social"],"Ice Breakers:\n- What was your first job?\n- What is the best trip you have taken?"),
 ("2026-12-08T10:00","Work",["meetings"],"Standup notes\nRaj is blocked on the API keys. Dana wants the Q4 report draft by Wednesday."),
 ("2026-12-01T10:00","Personal",["todo"],"Todo\n- [ ] Book car service\n- [ ] Renew passport"),
 ("2026-10-28T07:00","Health",["running"],"Ran 5km in 29:10. Knee hurt a bit."),
 ("2026-11-15T07:00","Health",["running"],"Ran 5km in 27:40 along the river."),
 ("2026-12-10T07:00","Health",["sleep"],"Slept 5 hours, felt awful all day."),
 ("2026-09-20T10:00","Books",["books"],"Deep Work by Cal Newport: schedule every minute of your day and protect long blocks of focus."),
 ("2026-09-21T10:00","Books",["books"],"Atomic Habits: make good habits obvious, attractive, easy and satisfying."),
 ("2026-10-18T10:00","Food",["recipe"],"# Chickpea curry\n\n## Ingredients\n- 1 onion\n- 2 garlic cloves\n- 1 tin chickpeas\n- 1 tin coconut milk\n- 2 tbsp curry paste\n- A handful of spinach\n\n## Steps\n1. Fry the onion and garlic.\n2. Add the curry paste and cook for a minute.\n3. Add the chickpeas and coconut milk and simmer for 15 minutes.\n4. Stir in the spinach."),
 ("2026-01-02T10:00","Personal",["goals"],"# Goals for this year\n\n- Deadlift 120kg\n- Read 20 books\n- Save $5,000 for Japan\n- Run a half marathon"),
 ("2026-12-09T15:00","Work",["meetings"],"# Project sync\n\n## Decisions\n- Launch moves to 15 January\n- Export moves to January\n\n## Actions\n- Lena: update the roadmap\n- Lena: email the beta testers\n- Sam: fix the login bug"),
 ("2026-10-01T10:00","Work",["reporting"],"# Database choice\n\nDecided to use MongoDB for the reporting service."),
 ("2026-11-25T10:00","Work",["reporting"],"Changed my mind: we use Postgres, not MongoDB, for the reporting service."),
 ("2026-10-03T10:00","Money",["rent"],"Rent is $1,800 a month."),
 ("2026-12-02T10:00","Money",["rent"],"Rent goes up to $1,950 in January."),
 ("2026-10-31T10:00","Money",["budget"],"# Budget October\n\nRent 1800. Groceries 420. Eating out 160."),
 ("2026-11-30T10:00","Money",["budget"],"# Budget November\n\nRent 1800. Groceries 380. Eating out 90."),
 ("2026-11-03T10:00","Ideas",["voice-memo"],"Voice memo idea: a podcast about local history, ten minutes an episode."),
 ("2026-11-12T10:00","Ideas",["voice-memo"],"Voice memo idea: a weekly newsletter of cheap weekend trips."),
 ("2026-12-01T11:00","Health",["dentist"],"Dentist filling on 18 December at 10am."),
 ("2026-11-04T10:00","Tech",["cloud"],"# Cloud computing\n\nCloud computing is the delivery of computing services over the internet: servers, storage and databases."),
 ("2026-11-05T10:00","Tech",["cloud"],"Serverless means you run functions without managing servers. AWS Lambda bills per call."),
 ("2026-11-06T10:00","Tech",["cloud"],"Service models: IaaS, PaaS and SaaS."),
 ("2026-11-07T10:00","Tech",["cloud"],"Three lectures left in cloud computing before the exam."),
 ("2026-11-02T10:00","Uni",["exam"],"Cloud computing exam on 24 November at 9am in Hall B."),
 ("2026-12-11T10:00","Work",["meetings"],"# 1:1 with Dana\n\nDana asked for a plan by 20 December. We decided to hire a contractor for testing."),
 ("2026-08-01T10:00","Social",["social"],"# The Complete Social Skills Guide\n\nListen more than you talk. Ask open questions. Remember names."),
 ("2026-08-03T10:00","Social",["social"],"Small talk is a skill, not a talent: practise with baristas."),
 ("2026-08-05T10:00","Social",["social"],"Eye contact: hold it for three seconds, then look away."),
 ("2026-08-07T10:00","Social",["social"],"Follow up on what people told you last time."),
]


def seed(session) -> dict[str, int]:
    """Create the notes dated as the audit dated them; returns first line -> id."""
    from tessellate.entry import manager

    ids: dict[str, int] = {}
    for made, category, tags, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
        ids[content.split("\n", 1)[0].lstrip("# ")] = entry.id
    session.commit()
    return ids


#: (text, due, made, done): seven reminders as the audit's notebook had them,
#: two overdue, one due today, four ahead (L-chat-484).
REMINDERS = [
 ("Book car service", "2026-12-09T09:00", "2026-12-01T10:00", False),
 ("Renew passport", "2026-12-11T09:00", "2026-12-01T10:00", False),
 ("Call the bank", "2026-12-12T16:00", "2026-12-07T10:00", False),
 ("Send Dana the plan", "2026-12-18T09:00", "2026-12-11T10:00", False),
 ("Dentist filling", "2026-12-18T10:00", "2026-12-01T11:00", False),
 ("Pay rent", "2026-12-31T09:00", "2026-12-02T10:00", False),
 ("Email the beta testers", "2026-12-15T09:00", "2026-12-09T15:00", False),
]


def seed_reminders(session) -> None:
    """Add `REMINDERS`, dated as the audit dated them."""
    from tessellate.core.database import Reminder

    for text, due, made, done in REMINDERS:
        session.add(Reminder(text=text, due_at=datetime.fromisoformat(due), done=done, created_at=datetime.fromisoformat(made)))
    session.commit()
