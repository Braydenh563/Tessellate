"""One seeded notebook for the answer-reader rows (L-chat-741 to 755, 760, 761): the notes the deep audit of
2026-12-19 quoted, with the documents, goal and reminders beside them. The clock is the suite's fixed one."""

from __future__ import annotations

from datetime import timedelta

from tests._clock import SUITE_LOCAL

#: (days before the suite's now, category, content)
NOTES = [
    (40, "Uni", "Accounting exam on 12 January at 9am in Hall A. Revise the ledger chapters."),
    (39, "Uni", "Marketing Principles exam is on 14 January at 2pm."),
    (38, "Uni", "Accounting lecture notes: debits and credits, the trial balance."),
    (37, "Uni", "Accounting tutorial: bring the ledger worksheet."),
    (30, "Personal", "Things to sort out before Christmas\n\nWrap presents. Book the flights. Buy a card for Nan."),
    (60, "Personal", "# About me\n\nI am 21. I live in Perth and study IT at uni."),
    (25, "Health", "# Golf lesson\n\nKeep the left arm straight, rotate the hips first."),
    (24, "Health", "Started playing golf in March. I started playing golf in March with my dad."),
    (23, "Money", "Spent 85 dollars on golf balls and a glove."),
    (22, "Money", "Pay is 28 dollars an hour at the cafe."),
    (21, "Work", "Christmas roster: I have Christmas Day off."),
    (20, "Uni", "The tutor said sorry about the delay. She gave me three extra days for the essay."),
    (19, "Books", "# Books to read\n\nAtomic Habits, Deep Work, The Overstory."),
    (18, "Books", "# Atomic Habits\n\nThe quote I like: \"You do not rise to the level of your goals. You fall to the level of your systems.\""),
    (17, "Food", "# Ramen\n\nAt Gilligan's the ramen was great. I mention ramen to everyone."),
    (16, "Life", "Idea for the cafe: a loyalty card for regulars. Mention it to Karen."),
    (15, "People", "Karen is my manager. Karen changed the roster on Friday."),
    (14, "People", "Karen sent the new menu."),
    (13, "Uni", "The IT subject is Database Systems with Dr Patel."),
    (12, "Money", "# Budget\n\nRent 220. Groceries 90. Eating out 40."),
    (11, "Life", "Jess's birthday party is on Saturday 2 January at her place in Leederville."),
    (10, "Health", "Gym on Mondays and Thursdays at 6am. Skipped the gym twice this week."),
    (9, "Money", "Mazda 3 costs 8200 dollars. Corolla costs 7900 dollars."),
    (8, "Money", "I bought a used Fujifilm X-T30 for 650 dollars."),
]


def seed(session) -> None:
    from tessellate.core.database import Document, Goal, GoalItem, Reminder
    from tessellate.entry import manager

    now = SUITE_LOCAL
    for days, category, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category)
        entry.created_at = entry.updated_at = now - timedelta(days=days, hours=1)
    for title, body in [
        ("Marketing essay draft", "The essay argues that brand trust drives repeat purchase. Word count so far is small."),
        ("test-checklist", "- [ ] one\n- [ ] two\n- [ ] three\n- [x] four\n- [ ] five"),
        ("Car comparison", "| Car | Year | Price |\n| --- | --- | --- |\n| Mazda 3 | 2016 | 8200 |\n| Corolla | 2014 | 7900 |"),
    ]:
        session.add(Document(title=title, content=body))
    goal = Goal(title="Get fit", kind="goal")
    session.add(goal)
    session.flush()
    for step in ("Join the gym", "Run 5km"):
        session.add(GoalItem(goal_id=goal.id, text=step))
    for text, days in [("Book golf lesson with Sam", 3), ("Buy a dessert for Jess's party", 12)]:
        session.add(Reminder(text=text, due_at=(now + timedelta(days=days)).replace(tzinfo=None), done=False))
    session.commit()


def seed_today(session) -> None:
    """Two boards and two notes made today, beside the documents the seed made (L-chat-755)."""
    from tessellate.entry import manager

    for title in ("test", "Semester plan"):
        board = manager.create_entry(session, f"# {title}\n\nA board.", category_name="Uni")
        board.is_board = True
    for text in ("Pick up the parcel on the way home.", "Call the dentist about the crown."):
        manager.create_entry(session, text, category_name="Life")
    session.commit()
