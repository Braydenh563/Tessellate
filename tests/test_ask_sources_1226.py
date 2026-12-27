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
    #: The page's one reader of a task line, the boot script's own block.
    lists = (ROOT / "frontend" / "js" / "markdown.js").read_text().split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]
    places = (ROOT / "frontend" / "js" / "chat-attach.js").read_text(encoding="utf-8")
    lists += places[places.index("function textPlace(") : places.index("//: A toggle that is on says so")]
    script = (
        lists + "\nglobalThis.window = { AnswerKit: {} }; globalThis.lazyScript = () => {}; globalThis.onViewportResize = () => {}; globalThis.document = { addEventListener() {} }; globalThis.plainText = (t) => t;\n"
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


def test_a_line_is_quoted_without_its_marks():
    note = "> - [x] Order the paper envelopes\n2. Order the jam jars"
    assert cited("Order paper envelopes.", note)["text"] == "Order the paper envelopes"
    assert cited("Order jam jars.", note)["text"] == "Order the jam jars"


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
        ("Two of your notes mention the hall:1", False),
        ("Your notes on the hall say this: [2]", False),
        ("Would you like me to add a reminder?", False),
        ("Hello, happy to help with that.", False),
        ("The drawer is in the hall.", True),
        ("Sure enough, the drawer in the hall is the one your notes pick for the seed library.", True),
    ],
)
def test_greetings_lead_ins_and_questions_are_not_counted(sentence, counted):
    assert run(f"P.claimsSomething({json.dumps(sentence)})") is counted


@pytest.mark.parametrize("sentence, counted", [
    ("These are the notes I found.", False),
    ("I found the following in your notes.", False),
    ("The hall drawer holds the seed packets.", True),
    ("These are due on 3 May.", True),
])
def test_a_sentence_that_only_introduces_the_list_under_it_is_not_counted(sentence, counted):
    """The owner's answer said "2 of 9 sentences have no source" of a line that only led into its list (L-chat-8504)."""
    assert run(f"P.claimsSomething({json.dumps(sentence)}, true)") is counted
    assert run(f"P.claimsSomething({json.dumps(sentence)})") is True


def test_the_foot_says_one_thing_about_the_whole_answer():
    assert run("P.sourcesFootLine({ total: 3, missing: 0, sources: 2 })") == "Every sentence came from these 2 notes."
    assert run("P.sourcesFootLine({ total: 1, missing: 0, sources: 1 })") == "Every sentence came from this note."
    assert run("P.sourcesFootLine({ total: 5, missing: 2, sources: 2 })") == "2 of 5 sentences have no source in your notes."
    #: No note used: the app's own notice says so, once.
    assert run("P.sourcesFootLine({ total: 3, missing: 3, sources: 0 })") == ""
    #: A linked board is a source with no row, so no count is claimed over the rows listed.
    assert run("P.sourcesFootLine({ total: 3, missing: 0, sources: 2, linked: true })") == "Every sentence has a source."


def test_an_aside_and_the_apps_own_remark_are_not_sentences_to_source():
    said = ["(Your notes say this three times.)", "(document Seed library)", "There is nothing in these notes about “treasurer”.",
            "You were talking about seed; ask me what else.", "The hinge arrived (on Monday)."]
    assert run(f"{json.dumps(said)}.map((s) => P.claimsSomething(s))") == [False, False, False, False, True]


HINGE = "Seed library: The hinge arrived."


def found(sentence: str, *notes):
    pool = [{"key": f"note:{i}", "content": n[0], "created": n[1], "private": n[2] if len(n) > 2 else False} for i, n in enumerate(notes, 1)]
    return run(f"P.supportedLine({json.dumps(pool)}, {json.dumps(sentence)})")


def test_a_sentence_with_no_citation_finds_its_line_among_the_answers_notes():
    #: The composer's own framing and its date are not claims the line has to say; the date is the note's day.
    hit = found("Earlier, on December 26, you noted The hinge arrived.", (NOTE, "2026-12-10T09:00:00"), (HINGE, "2026-12-26T09:00:00"))
    assert hit["key"] == "note:2" and hit["unit"]["text"] == HINGE


@pytest.mark.parametrize(
    "sentence",
    [
        "Priya comes up in four notes.",
        "The hinge broke.",
        "The hinge has not arrived.",
        "Earlier, on December 3, you noted The hinge arrived.",
        "The 3 hinges arrived.",
        "Arrived.",
    ],
)
def test_a_sentence_no_note_strongly_supports_has_no_source(sentence):
    assert found(sentence, (HINGE, "2026-12-26T09:00:00")) is None


def test_a_locked_private_note_never_lends_its_line():
    assert found("The hinge arrived.", (HINGE, "2026-12-26T09:00:00", True)) is None


def test_two_notes_that_fit_alike_are_not_chosen_between():
    assert found("The hinge arrived.", (HINGE, "2026-12-26T09:00:00"), ("The hinge arrived.", "2026-12-20T09:00:00")) is None
    #: The date settles it.
    assert found("On December 20 the hinge arrived.", (HINGE, "2026-12-26T09:00:00"), ("The hinge arrived.", "2026-12-20T09:00:00"))["key"] == "note:2"


def test_a_note_saved_twice_is_one_line_not_a_choice():
    twice = ((HINGE, "2026-12-26T09:00:00"), (HINGE, "2026-12-26T10:00:00"))
    assert found("Earlier, on December 26, you noted The hinge arrived.", *twice)["key"] == "note:1"


def test_an_app_link_is_a_source_and_the_count_is_taken_from_the_page():
    code = SOURCE.read_text()
    assert 'a[href^="#/"]' in code and "sourcesCounts" not in code and "quoted line came" not in code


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


def test_marks_the_servers_line_lost_are_not_an_edit():
    note = "# Rota\n\n- [ ] Water the **greenhouse** on [Mondays](https://example.org), ask [[Priya|her]]"
    row = {"note_id": 1, "source": "Water the greenhouse on [Mondays](https://example.org), ask her"}
    assert "line" in quoted(row, note, {"content": note})
    assert quoted(row, note, {"content": note.replace("Mondays", "Fridays")})["why"].startswith("Edited")


def test_a_boards_line_is_looked_for_in_its_words_not_its_entry():
    tree = {"title": "Garden plan", "roots": [{"kind": "text", "text": "Raised beds go by the south wall", "children": [{"kind": "link", "text": "", "children": []}]}]}
    outline = run(f"P.boardOutline({json.dumps(tree)})")
    assert outline == "# Garden plan\n\n- Raised beds go by the south wall\n  - (untitled) [link]"
    row = {"note_id": 5, "kind": "board", "source": "Raised beds go by the south wall"}
    assert quoted(row, None, {"content": outline}) == {"line": "Raised beds go by the south wall"}
    assert "/tree" in SOURCE.read_text()


def test_a_note_never_edited_is_not_called_edited():
    """The server's line can be a title or a figure the note does not hold word for word (L-chat-9654)."""
    row = {"note_id": 1, "source": "Envelopes, the list"}
    assert quoted(row, NOTE, {"content": NOTE}) == {"line": "Envelopes, the list"}
    assert quoted(row, None, {"content": NOTE}) == {"why": "No single line of this note says it."}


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


def test_the_cards_under_an_answer_are_not_its_sentences():
    """A checklist card's head and boxes were read as nine sentences, and one "has no source in your notes"."""
    skips = SOURCE.read_text().split("const SENTENCE_SKIPS = ")[1].split(";")[0]
    assert ".reply-panel" in skips
