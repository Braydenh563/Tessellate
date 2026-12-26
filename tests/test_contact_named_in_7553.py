"""Source text: the page is drawn in a browser; the reader of the passage is run here in node, from
contact-page.js's own code, and the marks were measured in the running app.

A contact's Named in passage marks their name and opens the note there (L-general-7553).
"""

import json
import subprocess
from pathlib import Path

CODE = (Path(__file__).resolve().parents[1] / "frontend/js/contact-page.js").read_text(encoding="utf-8")


def _parts(passage, names):
    wiring = (Path(__file__).resolve().parents[1] / "frontend/js/wiring.js").read_text(encoding="utf-8")
    escape = "function escapeForFind" + wiring.split("function escapeForFind", 1)[1].split("\n}", 1)[0] + "\n}"
    body = CODE.split("// NAMED-PARTS-BEGIN", 1)[1].split("// NAMED-PARTS-END", 1)[0]
    script = f"{escape}\n{body}\nconsole.log(JSON.stringify(namedParts({json.dumps(passage)}, {json.dumps(names)})));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_name_is_marked_as_a_word_and_the_place_starts_at_it():
    said = _parts("…also met @Al and Al (Jr.) Low for tea…", ["Al", "Al (Jr.) Low"])
    assert [p["text"] for p in said["parts"] if p["hit"]] == ["Al", "Al (Jr.) Low"]
    assert "".join(p["text"] for p in said["parts"]) == "…also met @Al and Al (Jr.) Low for tea…"
    assert said["place"] == "Al and Al (Jr.) Low for tea"


def test_a_passage_without_the_name_has_no_place():
    assert _parts("Zoë was there", ["Zo"]) == {"parts": [{"text": "Zoë was there", "hit": False}], "place": ""}


def test_the_place_is_whole_words_and_short():
    place = _parts("Ada " + "walked " * 20, ["Ada"])["place"]
    assert place.startswith("Ada walked") and len(place) <= 60 and place.endswith("walked")


def test_the_passage_is_cut_round_the_name_and_not_round_part_of_another_word(client):
    made = client.post("/contacts", json={"name": "Al"}).json()
    text = "Also " + "walked a long way. " * 30 + "Then @Al arrived."
    note = client.post("/entries", json={"content": text})
    assert note.status_code in (200, 201), note.text
    (row,) = client.get(f"/contacts/{made['id']}").json()["named_in"]
    assert "@Al arrived" in row["passage"]
