"""The note's selection menu marks a guess, and what it says and undoes for each answer the server gives.

`markAsGuess` is run in Node with the server and the notices stood in for; `tests/test_guess_by_hand.py` has the route."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _run(reply: dict, press: str = "") -> dict:
    source = frontend_text("selection-popup.js")
    body = source[source.index("async function markAsGuess") : source.index("function wrapFieldSelection")]
    script = f"""
const sent = [], said = [], undo = [], events = [];
const document = {{ dispatchEvent: (event) => events.push(event.type) }};
const apiJson = async (path, o) => {{ sent.push([path, JSON.parse(o.body)]);
  const r = {json.dumps(reply)}; if (r.refused) throw new Error(r.refused); return r;
}};
const toast = (words, bad) => said.push([words, Boolean(bad)]);
const offerUndo = (label, words, back, again) => {{ said.push([words, false]); undo.push(back, again); }};
let action = null;
const toastAction = (words, label, run) => {{ said.push([words, label]); action = run; }};
const voiceLine = () => "no";
{body}
(async () => {{
  await markAsGuess("my knee", 7);
  const [press] = [{json.dumps(press)}];
  if (press.includes("action")) await action();
  if (press.includes("undo")) await undo[0]();
  if (press.includes("again")) await undo[1]();
  console.log(JSON.stringify({{ sent, said, events: events.length }}));
}})();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


GUESS = {"id": "3-ab", "entry_id": 7, "due": "2099-06-06", "quote": "My knee says rain.", "state": "marked", "before": None}


def test_a_mark_says_when_it_is_asked_and_undo_gives_back_what_the_sentence_held():
    ran = _run(GUESS | {"before": "dropped"}, "undo again")
    assert ran["said"][0][0].startswith("Marked as a guess. After ") and "2099" in ran["said"][0][0]
    assert ran["sent"] == [
        ["/promises/guesses", {"entry_id": 7, "words": "my knee"}],
        ["/promises/guesses/3-ab/undo", {"entry_id": 7, "before": "dropped"}],
        ["/promises/guesses", {"entry_id": 7, "words": "my knee"}],
    ]
    assert ran["events"] == 3  # an open Promises list hears of each


def test_one_past_its_day_is_said_to_be_asked_now():
    assert _run(GUESS | {"due": "2020-01-01"})["said"] == [["Marked as a guess. Promises asks now how it turned out.", False]]


def test_one_read_as_a_guess_already_can_be_said_to_be_none_and_that_undone():
    ran = _run(GUESS | {"state": "waiting"}, "action undo")
    assert ran["said"][0][1] == "Not a guess"
    assert [body for _, body in ran["sent"][1:]] == [{"state": "dropped"}, {"state": "clear"}]


def test_an_answered_one_is_left_and_a_refusal_is_said_in_the_servers_words():
    assert _run(GUESS | {"state": "answered", "before": "partly"})["said"] == [["You have marked that guess already: partly right.", False]]
    assert _run({"refused": "Select words from one plain sentence of the note."})["said"] == [["Select words from one plain sentence of the note.", True]]


@pytest.mark.parametrize(
    "note, field, sealed, shown",
    [("7", "null", "false", 1), ("null", "null", "false", 0), ('"/media/a.png"', "null", "false", 0), ("7", "{}", "false", 0), ("7", "null", "true", 0)],
)
def test_the_item_is_for_the_words_of_an_ordinary_note(note, field, sealed, shown):
    source = frontend_text("selection-popup.js")
    body = source[source.index("function guessItem") : source.index("//: A sentence of a note is a guess because")]
    script = f"const selectionPopupField = {field}, makeMenuItem = (label) => label;\n{body}\nconsole.log(guessItem('a', {note}, {sealed}).length)"
    assert int(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout) == shown


def test_the_guesses_to_come_are_shut_until_opened_and_each_can_be_taken_away():
    """Source text: drawn by the browser, and there is no unit harness for this view."""
    view = frontend_text("promises-view.js")
    assert "later: false }" in view and 'more.className = "' not in view
    assert '"ghost disclosure-row"' in view and '"aria-expanded", String(view.later)' in view
    assert 'answer(item, NOT_ONE, laterRows, "[aria-haspopup]")' in view
