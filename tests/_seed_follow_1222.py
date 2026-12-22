"""The notebooks of the follow-up audits of 2026-12-22 (a1, b1, c1), as their findings quote
them: one trip and its phrase list, a budget and its project, people named in short notes, a
recipe, a boiler, a training log. One set of notes for the three, so a follow-up has somewhere
wrong to go. The clock is fixed at Tuesday 22 December 2026, 09:00."""

from __future__ import annotations

from datetime import datetime

NOW = datetime(2026, 12, 22, 9, 0)

#: (made, category, tags, content)
NOTES = [
 ("2026-11-20T10:00", "Travel", ["portugal"], "# Portugal trip\n\nTen days in May: 4 nights Lisbon, 3 nights Porto, 3 nights Lagos. Staying at Casa do Bairro in Lisbon. Budget is €2,400 for two."),
 ("2026-11-21T10:00", "Travel", ["portugal"], "# Useful phrases\n\nObrigado is thank you. Uma bica is an espresso in Lisbon, um cimbalino in Porto. A conta, por favor is the bill."),
 ("2026-10-02T10:00", "Travel", ["japan"], "# Japan trip\n\n3 to 17 April. Tokyo first, then stay near Gion for four nights. Fushimi Inari early. Budget is $5,000."),
 ("2026-10-03T10:00", "Travel", ["japan"], "A 14 day JR pass costs more than single tickets for this route."),
 ("2026-12-01T10:00", "Work", ["harbor"], "# Harbor project\n\nBooking app for Northwind. Launch is 10 March 2027. Priya is the PM, Maya is the lead designer.\n\n- [ ] Prototype review with Northwind on 12 January\n- [x] Seat picker"),
 ("2026-12-10T10:00", "Work", ["harbor"], "# Harbor budget check\n\nSpent $31,200 of $84,000 so far. Design is $4,000 over its line, backend is under by $6,500."),
 ("2026-12-02T10:00", "Travel", ["travel"], "# Lisbon budget\n\nFlights 312, apartment 940, food 400."),
 ("2026-12-03T10:00", "Work", ["orion"], "# Project Orion\n\nOrion is the billing rewrite. Owner: Sam Lee. Goal: cut failed payments by half. Deadline is 26 February 2027.\n\n- [ ] Write the migration plan\n- [ ] Book the load test\n- [x] Pick the queue"),
 ("2026-12-04T10:00", "Work", ["orion"], "# Meeting with Sam\n\nPriya will own the data migration. Sam wants a demo by the end of January. The review is on Thursday 7 January at 2pm."),
 ("2026-12-05T10:00", "People", ["people"], "# Priya Shah\n\nPM on Harbor. She wants the status note by Fridays. Her birthday is 4 June."),
 ("2026-12-06T10:00", "People", ["people"], "# Sam Lee\n\nMy manager. He wants a one page summary of Orion each Monday. His partner is Jo."),
 ("2026-12-06T11:00", "People", ["people"], "# Tom Becker\n\nWorks Monday to Thursday. Runs the Harbor backend."),
 ("2026-11-02T10:00", "Food", ["recipe"], "# Sourdough recipe\n\n500 g flour, 350 g water, 100 g starter, 10 g salt. Bulk ferment 5 hours at 24 C. Bake at 250 C for 40 minutes with the lid on."),
 ("2026-12-19T10:00", "Food", ["recipe"], "Last loaf was dense. Probably underproofed. Try 6 hours bulk next time."),
 ("2026-10-12T10:00", "Food", ["recipe"], "Tomato soup: roast the tomatoes first, add a little smoked paprika. Serves 4."),
 ("2026-11-30T10:00", "Home", ["home"], "# Boiler\n\nServiced 4 October 2026 by Dave, £90. Serial 21-19-04. Pressure should sit at 1.5 bar."),
 ("2026-12-18T10:00", "Health", ["running"], "# Training log\n\nRan 5 km on Sunday, easy. Knee fine."),
 ("2026-11-10T10:00", "Health", ["running"], "# Marathon training plan\n\nGoal: under 4 hours in Copenhagen on 9 May. Current weekly volume 42 km, up to 60 km by March. Long run on Sundays."),
 ("2026-12-12T10:00", "Health", ["running"], "Ran 8 km along the river, legs heavy, 48 minutes."),
 ("2026-12-07T10:00", "Health", ["health"], "# Health log\n\nGP: Dr. Imani Hughes at Riverside Practice. Allergic to penicillin. Last prescription: -1.25 left, -1.50 right."),
 ("2026-10-20T10:00", "Home", ["car"], "# Car\n\nSkoda Octavia. MOT is due 19 May 2027. Insurance renews in August. Tyres $950."),
 ("2026-09-20T10:00", "Books", ["books"], "# Reading list\n\n- Piranesi\n- The Second Sleep\n- Middlemarch"),
 ("2026-12-08T10:00", "Books", ["books"], "Reading Thinking in Systems: stocks and flows. Halfway."),
 ("2026-12-09T10:00", "Books", ["books"], "Reading The Overstory at bedtime, slow and lovely."),
 ("2026-09-21T10:00", "Books", ["books"], "A garden is an argument with time. The second draft of the gardens essay should open on that."),
 ("2026-12-11T10:00", "Personal", ["admin"], "Passport expires 14 March 2027. Renew two months before."),
 ("2026-12-13T10:00", "Money", ["rent"], "Rent is $2,150 a month, due on the 1st."),
 ("2026-12-14T10:00", "Work", ["statistics"], "# Statistics course\n\nTaught by Dr. Lin. A second midterm on 3 February. Standard deviation is the root of the variance."),
 ("2026-12-15T10:00", "Personal", ["family"], "Mum's birthday is on 3 January. Get her the blue scarf."),
 ("2026-12-16T10:00", "Home", ["garden"], "Tomato blight last year: more spacing, water at the base, remove lower leaves."),
]


def seed(session) -> dict[str, int]:
    """Create the notes dated as listed; returns first line -> id."""
    from tessellate.entry import manager

    ids: dict[str, int] = {}
    for made, category, tags, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
        ids[content.split("\n", 1)[0].lstrip("# ")] = entry.id
    session.commit()
    return ids
