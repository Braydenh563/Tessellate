"""Source text: the Guessed chips run in node on a stand-in form; where they sit and when they show is markup and CSS.

L-general-2322, the review of 2026-12-22: the chips under a new note arrived in the middle of a press on Save and moved
it, showed on a private note, and doubled up when a save beat the read."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def run():
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run(
        [NODE, str(ROOT / "tests" / "_capture_guess_node.js"), str(JS / "capture-guess.js")],
        capture_output=True, text=True, timeout=60,
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_save_asks_for_the_next_notes_guesses_without_a_new_focus(run):
    assert run["first"] == ["category:Work"]
    assert run["askedOnReset"] == 2 and run["emptiedOnReset"] == []
    assert run["next"] == ["category:Work"]
    assert run["askedOncePerNote"] == 2


def test_a_press_on_save_holds_the_button_when_a_row_above_it_comes_or_goes(run):
    """The offers row hid in the middle of a press, Save rose 33px, and nothing was sent."""
    assert run["held"] == [7]


def test_an_answer_for_the_note_before_adds_no_chip(run):
    assert run["afterALateAnswer"] == ["tag:new"]


def test_an_undo_after_the_save_does_not_double_a_chip(run):
    assert run["takenOff"] == []
    assert run["undoneAfterASave"] == ["category:a", "category:b"]


def test_a_tag_is_an_offer_that_only_a_press_adds(run):
    """A plus chip, like the tag suggestions above Save: pressed, the tag is in the Tags field as if typed, and
    nothing is counted against the offer."""
    assert run["offered"] == ["ph:x category:Work", "ph:plus sea"]
    assert run["pressed"] == {"field": "typed, sea", "heard": 1, "left": ["category:Work"], "said": 0, "undos": 0}


def test_an_offer_is_named_adds_no_second_spelling_and_hands_the_focus_on(run):
    assert run["names"] == ["Add tag work", "Add tag sea"]
    assert run["sameWord"] == "Work", "Work is there already, however it is spelled"
    assert run["toNext"] == "ph:plus sea"
    assert run["toField"] == ["Tags", "", 1], "the field takes the focus and its tag list stays shut"
    assert run["touch"] == ["Tags", "none", ""], "on touch no keyboard until the field is pressed"


def test_the_row_sits_under_save_so_it_can_never_move_it():
    page = (ROOT / "frontend" / "surfaces" / "notes.html").read_text()
    assert page.index('id="save-btn"') < page.index('id="capture-defaults"') < page.index('id="save-status"')


def test_a_private_note_shows_no_guess_and_sends_none():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text()
    rule = re.search(r'#entry-private\[aria-pressed="true"\]\) \+ #capture-defaults \{\s*display: none;', css)
    assert rule, "the row hides on the lock itself, so every way of pressing it counts"
    assert 'filter((c) => c.offsetParent)' in (JS / "capture-save.js").read_text(), "Save takes only the chips that show"


def test_every_reset_of_the_form_is_heard():
    assert 'dispatchEvent(new Event("reset"))' in (JS / "capture-ask-more.js").read_text()


def test_a_word_tune_save_that_finds_none_held_writes_nothing():
    """Adapt to me off, then on, while a save waited: `{}` went out and wiped the weights on disk."""
    if not NODE:
        pytest.skip("node is not installed")
    probe = """
      const src = require("fs").readFileSync(process.argv[1], "utf8")
        .replace("Object.assign(window, {", "Object.assign(window, { docTuneSave,");
      const sent = [], win = {}, cache = { word_tune: null };
      require("vm").runInNewContext(src, { window: win, document: {}, prefsCache: cache, setTimeout() {}, clearTimeout() {},
        Event: function () {}, apiJson: (_p, o) => (sent.push(o.body), Promise.resolve()) });
      win.docTuneSave(); cache.word_tune = { alpha: 1 }; win.docTuneSave();
      console.log(JSON.stringify(sent));
    """
    out = subprocess.run([NODE, "-e", probe, str(JS / "documents-complete.js")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert [json.loads(body) for body in json.loads(out.stdout)] == [{"word_tune": {"alpha": 1}}]
