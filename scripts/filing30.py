"""Filing accuracy over 30 everyday notes (Fable audit 2026-12-20, L-general-870).

usage: filing30.py PORT [wait seconds]; expects the 13 categories of the audit's
seeded notebook (Courses & Study, Work, Hobbies, Money, People, Travel, Health,
Home, Ideas, Reading, Personal, Cooking, Decisions), each with a few filed notes.
"""
import sys
import time

import requests

PORT = sys.argv[1]
B = f"http://127.0.0.1:{PORT}"
S = requests.Session()
S.headers["X-Auth-Token"] = S.post(B + "/auth/unlock", json={"password": "testpassword123"}).json()["token"]
N = [("Courses & Study","Lecture 5 notes: depreciation. Straight line versus reducing balance. Residual value matters."),
("Work","Roster next week: Saturday 7 to 3, Sunday off. Karen approved leave for 9 January."),
("Hobbies","Shot 91 at Riverside, new best. Driver finally straight."),
("Money","Coffee 5. Lunch 13.50. Petrol 58."),
("People","Tom's birthday is 14 February. He wants a new putter."),
("Travel","Booked flights to Tokyo, 1 July, Jetstar, 780 dollars return."),
("Health","Physio said to stretch hamstrings twice a day for the next two weeks."),
("Home","Landlord is coming Thursday to fix the oven. Smoke alarm battery needs replacing."),
("Ideas","Idea: a study timer that locks my phone for 25 minutes."),
("Reading","Started reading Project Hail Mary. 80 pages in, great so far."),
("Personal","Felt flat today. Skipped the gym and watched TV. Need an earlier night."),
("Cooking","Banana bread: 3 ripe bananas, 2 cups flour, 1 egg, half a cup of sugar. 180 degrees for 50 minutes."),
("Decisions|Money","Decided to buy the Corolla. Dad is right about safety."),
("Home|Personal","- [ ] buy milk\n- [ ] post Mum's card\n- [ ] renew rego"),
("Money","https://www.ato.gov.au/calculators tax return due 31 October"),
("Courses & Study","def mean(xs): return sum(xs)/len(xs)  # for stats lab"),
("People","0412 555 198 Raj mobile"),
("Personal|Ideas|Reading|Uncategorised","\"The best time to plant a tree was 20 years ago.\""),
("Courses & Study","Meeting with group Monday 4pm library level 2. Agenda: split the ratio section, pick a slides template."),
("Work","KPMG interview Tuesday 10am, level 12, 727 Collins St. Bring ID."),
("Uncategorised","ok"),
("Money|Home","The car rego is due 3 March, 890 dollars."),
("Courses & Study","Dr Marsh office hours Wednesday 2 to 4, building N room 3.12"),
("Health","Sleep 7.5 hours, felt great. No caffeine after 2pm works."),
("Travel","Kyoto: book the ryokan before March. Budget 250 a night."),
("Courses & Study","Password for the uni portal is maple-river-88"),
("Hobbies|Money","Bought new golf shoes, 140 dollars at Drummond."),
("People|Health","Mum called. Nonna is in hospital for a hip replacement, visiting Saturday."),
("Home","The plumber is coming on Tuesday between 8 and 12."),
("Work|Personal","Tired after the Sunday shift. Trade desk was flat out and I missed lunch.")]
made = []
for want, content in N:
    made.append((want, content, S.post(B + "/entries", json={"content": content}).json().get("id")))
time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 5)
right = 0
for want, content, note_id in made:
    filing = S.get(B + f"/entries/{note_id}/filing").json()
    category = filing.get("category")
    category = category.get("name") if isinstance(category, dict) else category
    good = (category or "Uncategorised") in want.split("|")
    right += good
    print("OK " if good else "BAD", category, filing.get("ai_confidence"), filing.get("filed_by"), (filing.get("why") or "")[:70], content[:45].replace("\n", " / "), sep=" | ")
print("right", right, "of", len(made))
