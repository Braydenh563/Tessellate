"""Notes for the chat8 asks (L-chat-741, 744, 745, 749, 750, 756). Clock: Sunday 20 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

NOW = datetime(2026, 12, 20, 10, 0)

NOTES = [
 ("2026-11-20T10:00", "Uni", ["accounting"], "# Accounting exam\n\nThe exam has 40 multiple choice questions and two essays. Study chapters 3 to 6."),
 ("2026-11-21T10:00", "Money", ["cars"], "# Car comparison\n\n| Car | Year | Price |\n|---|---|---|\n| Mazda 3 | 2016 | 8200 |\n| Corolla | 2014 | 7400 |\n| Civic | 2018 | 9100 |"),
 ("2026-11-22T10:00", "Money", ["budget"], "# Budget\n\nRent 220 dollars a week. Savings goal is 3000 dollars."),
 ("2026-11-23T10:00", "Money", ["tax"], "# Tax\n\nTax return due 31 October. The accountant costs 300 dollars."),
 ("2026-11-24T10:00", "Work", ["work"], "# Work plan\n\nFinish the report. Email Karen about the roster. Book the venue for the offsite. Review the budget with Sam. Update the website copy. Plan the first quarter hiring."),
 ("2026-11-25T10:00", "Work", ["work"], "# Work notes\n\nStandup went long. Raj is blocked on the API keys. Dana wants the draft by Wednesday."),
 ("2026-12-01T10:00", "Personal", ["todo"], "# Todo\n\n- [ ] Book car service\n- [ ] Renew passport\n- [x] Pay rent"),
]


def seed(session) -> None:
    from tessellate.entry import manager

    for made, category, tags, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()


def seed_open_work(session) -> None:
    """A checklist document and a goal with steps, beside the notes (L-chat-745)."""
    from tessellate.repo import documents as documents_repo
    from tessellate.repo import goals as goals_repo

    documents_repo.create(session, title="Test checklist", content="# Test checklist\n\n- [ ] Check login\n- [ ] Check export\n- [x] Check search\n", file_type="md")
    goals_repo.create(session, "Run a half marathon", target_date="2027-04-18", items=[{"text": "Run 10 km"}, {"text": "Buy shoes"}])
    session.commit()
