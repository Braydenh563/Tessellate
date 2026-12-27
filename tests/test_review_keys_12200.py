"""Source text: the sheet needs the app's global scope; a browser sweep drove it (2026-12-27: Space then 3 graded one card,
8 due to 7, and the note's name opened the note).

The review sheet is used from the keyboard, and each card leads back to its note (L-general-12200). Measured before: no
keys, and "From Cell biology" was plain text.
"""

import json
import subprocess
from pathlib import Path

SRS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "srs.js").read_text(encoding="utf-8")


def test_space_reveals_and_the_digits_grade() -> None:
    assert 'event.key === " "' in SRS and "/^[1-4]$/.test(event.key)" in SRS
    assert "answer.focus();" in SRS, "focus must not land on Again, or the Space that revealed would grade"


def test_a_card_opens_the_note_it_came_from() -> None:
    assert "flashEntry(id)" in SRS


def test_adding_cards_offers_the_review_at_once() -> None:
    menu = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "entry-menu.js").read_text(encoding="utf-8")
    assert 'added to your review.`, "Review"' in menu


def test_a_second_press_while_a_grade_is_saving_grades_nothing():
    """Two quick presses of 1 graded one card twice and dropped the card after it unseen."""
    text = SRS
    at = text.index("async function rate(grade) {")
    script = f"""
const sent = [], pile = [{{ id: 2 }}, {{ id: 3 }}];
let current = {{ id: 1 }}, due = 3;
const status = {{}}, toast = () => {{}}, pushUndo = () => {{}}, load = () => {{}}, show = () => {{ current = pile.shift() || null; }};
const apiJson = async (url) => {{ sent.push(url); return {{ before: {{}} }}; }};
let saving = false;
{text[at : text.index("async function fill()", at)]}
(async () => {{ await Promise.all([rate("good"), rate("good")]); await rate("good"); console.log(JSON.stringify([sent, current.id, due])); }})();
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [["/review/1/grade", "/review/2/grade"], 3, 1]


def test_the_empty_lists_own_words_are_kept_before_the_meetings_words_replace_them():
    """An empty Meetings list seen first left its hint under every other list that matched nothing."""
    text = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "notes-lazy.js").read_text(encoding="utf-8")
    body = text[text.index("function noMatchHint(box)") :]
    assert body.index("line.dataset.was ??=") < body.index("return emptyMeetings(box)")
