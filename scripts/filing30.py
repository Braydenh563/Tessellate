"""Filing accuracy over 30 everyday notes (Fable audit 2026-12-20, L-general-870).

usage: filing30.py PORT [wait seconds]; expects the 13 categories of the audit's
seeded notebook (Courses & Study, Work, Hobbies, Money, People, Travel, Health,
Home, Ideas, Reading, Personal, Cooking, Decisions), each with a few filed notes.
"""
import json
import sys
import time
from pathlib import Path

import requests

PORT = sys.argv[1]
B = f"http://127.0.0.1:{PORT}"
S = requests.Session()
S.headers["X-Auth-Token"] = S.post(B + "/auth/unlock", json={"password": "testpassword123"}).json()["token"]
FIXTURE = json.loads((Path(__file__).parent.parent / "tests" / "fixtures" / "filing30.json").read_text(encoding="utf-8"))
N = [(note["want"], note["content"]) for note in FIXTURE["notes"]]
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
