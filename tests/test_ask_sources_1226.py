"""Source text: the wiring needs a laid-out page, measured in the running app; the pure rules are run in node.

An answer that can be checked, its sources beside it (L-chat-8500, answer-sources.js).

The words an answer came from stand next to the sentence that used them: which line that is comes from the words
alone, and is never guessed. The pure rules are run in node; the wiring is read from the sources.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "frontend" / "js" / "answer-sources.js"
NOTE = "# Seed library\n\nThe seed library needs a drawer in the hall, dry and out of the sun.\n- [ ] Buy 40 paper envelopes. Ask Ada for tomato seeds."


def run(expression: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = (
        "globalThis.window = { AnswerKit: {} }; globalThis.lazyScript = () => {}; globalThis.onViewportResize = () => {}; globalThis.document = { addEventListener() {} }; globalThis.plainText = (t) => t;\n"
        f"require({json.dumps(str(SOURCE))});\n"
        "const P = window.AnswerKit.answerSources.pure;\n"
        f"console.log(JSON.stringify({expression}));"
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


def cited(sentence: str, content: str = NOTE, span=None):
    start, end = span or (None, None)
    return run(f"P.citedLine({json.dumps(content)}, {json.dumps(sentence)}, {json.dumps(start)}, {json.dumps(end)})")


def test_the_line_is_the_one_holding_the_sentences_words():
    line = cited("You need 40 paper envelopes.")
    assert line["text"] == "Buy 40 paper envelopes."
    assert NOTE[line["start"] : line["end"]] == "Buy 40 paper envelopes."


def test_the_servers_passage_is_looked_in_first():
    start = NOTE.index("Ask Ada")
    assert cited("Ada has tomato seeds.", span=(start, len(NOTE)))["text"] == "Ask Ada for tomato seeds."


@pytest.mark.parametrize("sentence", ["The greenhouse heater was repaired on Tuesday.", "It is what you noted.", "The hall was painted blue."])
def test_no_line_is_guessed(sentence):
    assert cited(sentence) is None


@pytest.mark.parametrize(
    "sentence, counted",
    [
        ("Here is what your notes say:", False),
        ("Would you like me to add a reminder?", False),
        ("Hello, happy to help with that.", False),
        ("The drawer is in the hall.", True),
        ("Sure enough, the drawer in the hall is the one your notes pick for the seed library.", True),
    ],
)
def test_greetings_lead_ins_and_questions_are_not_counted(sentence, counted):
    assert run(f"P.claimsSomething({json.dumps(sentence)})") is counted


def test_the_foot_says_one_thing_about_the_whole_answer():
    assert run("P.sourcesFootLine({ total: 3, missing: 0, sources: 2 })") == "Every sentence came from these 2 notes."
    assert run("P.sourcesFootLine({ total: 1, missing: 0, sources: 1 })") == "Every sentence came from this note."
    assert run("P.sourcesFootLine({ total: 5, missing: 2, sources: 2 })") == "2 of 5 sentences have no source in your notes."
    assert run("P.sourcesFootLine({ total: 3, missing: 0, sources: 2, quoted: true })") == "Every quoted line came from these 2 notes."
    #: No note used: the app's own notice says so, once.
    assert run("P.sourcesFootLine({ total: 3, missing: 3, sources: 0 })") == ""


def test_the_count_leaves_out_what_claims_nothing():
    support = {"sentences": 4, "supported": 2, "unsupported": ["Shall I set a reminder?", "The greenhouse is heated."]}
    assert run(f"P.sourcesCounts({json.dumps(support)})") == {"total": 3, "missing": 1}


def quoted(row, was, now):
    return run(f"P.quoteFor({json.dumps(row)}, 'You need 40 paper envelopes.', {json.dumps(was)}, {json.dumps(now)})")


def test_a_binned_private_or_edited_note_says_so_instead_of_a_line():
    row = {"note_id": 1}
    assert quoted(row, NOTE, {"content": NOTE}) == {"line": "Buy 40 paper envelopes."}
    assert quoted(row, NOTE, None) == {"why": "This note is in the bin or gone."}
    #: Locked: not even the copy saved with the chat lends a word.
    locked = {"is_private": True, "content": "Private note: unlock to read it."}
    assert quoted(row, NOTE, locked) == {"why": "Private note. Unlock to see the line."}
    assert quoted(row, NOTE, {"content": "Buy 12 jars."}) == {"why": "Edited since this answer. Open the note to check."}
    assert quoted(row, "Nothing alike.", {"content": "Nothing alike."}) == {"why": "No single line of this note says it."}


def test_one_renderer_and_the_old_forms_are_gone():
    code = app_js_text()
    assert "Kit.answerSources(target" in code
    for gone in ("evidenceToggle", "renderEvidenceView", "answer-grounding-chip", "grounding-fold"):
        assert gone not in code, gone
    bundles = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text()
    assert bundles.count('"/js/answer-sources.js"') == bundles.count('"/js/answer-ground.js"')


def test_sentences_are_one_tab_stop_with_arrows_and_say_their_source():
    code = SOURCE.read_text()
    for needed in ('"aria-describedby"', '"aria-expanded"', "ArrowDown", "announce(", "isCollapsed"):
        assert needed in code, needed
