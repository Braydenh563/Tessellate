"""Source text: the offer is pressed in a browser; what it reads is run here, in node, from mention.js (L-general-6354).

The reader is run in node against mention.js's own code; the offer itself was driven in the app (CLAUDE.md 5).
"""

import json
import subprocess
from pathlib import Path

from tests._app_js import app_js_text


ROOT = Path(__file__).resolve().parents[1]
MENTION = (ROOT / "frontend/js/mention.js").read_text(encoding="utf-8")


def _between(mark):
    return MENTION.split(f"// {mark}-BEGIN", 1)[1].split(f"// {mark}-END", 1)[0]


PEOPLE = [
    {"contact": 1, "entity": None, "name": "Ada Lovelace", "names": ["Ada Lovelace", "Countess Lovelace"]},
    {"contact": 2, "entity": None, "name": "Will", "names": ["Will"]},
    {"contact": 3, "entity": None, "name": "Sam Lee", "names": ["Sam Lee"]},
    {"contact": 4, "entity": None, "name": "Sam Lee", "names": ["Sam Lee"]},
    {"contact": None, "entity": 9, "name": "Grace Hopper", "names": ["Grace Hopper"]},
]


def read(*texts):
    script = f"""
    {_between("MENTION-READER")}
    {_between("MENTION-NAMED")}
    const dir = mentionDirectory({json.dumps(PEOPLE)});
    console.log(JSON.stringify({json.dumps(texts)}.map((t) => namedIn(t, dir))));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_a_contacts_name_at_the_caret_is_read_with_its_link():
    full, other, lower, stop = read("I met Ada Lovelace", "with the Countess Lovelace ", "saw ada lovelace,", "(Ada Lovelace)")
    assert (full["words"], full["link"]) == ("Ada Lovelace", "[[@Ada Lovelace]]")
    assert full["start"] == len("I met ")
    assert full["end"] == len("I met Ada Lovelace")
    assert other["link"] == "[[@Ada Lovelace|Countess Lovelace]]"
    assert lower["link"] == "[[@Ada Lovelace|ada lovelace]]"
    assert stop["words"] == "Ada Lovelace"


def test_nothing_is_offered_where_a_name_is_not_meant():
    none = [
        "I will",                       # one word, not written as the name is
        "Ada Lovelaces",                # part of a longer word
        "@Ada Lovelace",                # already a mention
        "[[@Ada Lovelace",              # inside a link being written
        "[[Ada Lovelace",               # a note's title
        "`Ada Lovelace",                # code
        "see https://x.test/?n=Will",
        "met Sam Lee",                  # two contacts have it
        "read Grace Hopper",            # nobody's contact yet
        "[[@Ada Lovelace]] then Ada Lovelace",  # linked already
        "Ada\nLovelace",
    ]
    assert read(*none) == [None] * len(none)
    assert read("then Will")[0]["link"] == "[[@Will]]"


def test_the_offer_is_one_press_to_take_and_one_to_stop():
    js = app_js_text()
    offer = (ROOT / "frontend/js/name-offer.js").read_text(encoding="utf-8")
    assert "Stop offering" in offer
    assert 'prefs.set("nameOffer", "off")' in offer
    assert 'prefs.get("nameOffer", "on")' in js
    assert 'id: "pref-name-offer"' in (ROOT / "frontend/js/settings-rows.js").read_text(encoding="utf-8")
    html = (ROOT / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
    assert 'id="pref-name-offer"' in html


def test_taking_the_offer_is_an_undo_step_of_its_own():
    """Source text: Ctrl+Z is the browser's and CodeMirror's, pressed in the app (CLAUDE.md 5); this keeps both ways in."""
    offer = (ROOT / "frontend/js/name-offer.js").read_text(encoding="utf-8").split("function linkIn", 1)[1].split("function stop", 1)[0]
    assert "docUndoBreak" in offer and 'execCommand("insertText"' in offer
    assert offer.index("execCommand") < offer.index("editorSplice(surface")


def test_a_board_keeps_its_box_open_while_the_offer_has_the_keyboard():
    """Source text: a blur handler, driven in the app (CLAUDE.md 5): without it Tab ended the edit and Enter did nothing."""
    hold = (ROOT / "frontend/js/whiteboard-undo.js").read_text(encoding="utf-8").split("function wbHoldEdit", 1)[1][:900]
    assert hold.count(".name-offer") == 1 and hold.count("closest?.(holds)") == 2
