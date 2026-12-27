"""L-general-12201 (and 10051): every way a note is binned or deleted for good says what becomes of its reminders."""

from tests._js_run import JS, function, run

SAY = function("status-late.js", "remindersStay")
STANDS = """
const asked = [];
let answer = {};
const REFERENCE_COUNTS_BATCH = 60;
const apiJson = async (url) => { asked.push(url); if (!answer) throw new Error("off");
  return { counts: Object.fromEntries(url.split("=")[1].split(",").map((id) => [id, answer[id] || 0])) }; };
"""


def said(counts: str, call: str) -> str:
    return run(SAY, STANDS, f"answer = {counts}; return await {call};")


def test_one_note_and_its_reminders() -> None:
    assert said("{1: 1}", "remindersStay([1])") == " Its reminder stays set."
    assert said("{1: 3}", "remindersStay([1])") == " Its 3 reminders stay set."
    assert said("{}", "remindersStay([1])") == ""


def test_many_notes_are_added_up_and_asked_in_batches() -> None:
    ids = "Array.from({length: 130}, (_, i) => i + 1)"
    assert said("{1: 1, 70: 2, 130: 1}", f"remindersStay({ids})") == " Their 4 reminders stay set."
    assert run(SAY, STANDS, f"await remindersStay({ids}); return asked.length;") == 3
    assert said("{2: 1}", "remindersStay([1, 2])") == " Their reminder stays set."


def test_delete_for_good_says_the_link_goes() -> None:
    assert said("{1: 1}", "remindersStay([1], true)") == " Its reminder stays set, no longer linked to the note."
    assert said("{1: 1}", "remindersStay([1, 2], true)") == " Their reminder stays set, no longer linked to a note."


def test_nothing_to_ask_and_a_failed_count_say_nothing() -> None:
    assert said("{1: 1}", "remindersStay([])") == ""
    assert said("null", "remindersStay([1])") == ""


def test_every_path_that_bins_or_purges_notes_asks() -> None:
    """Source text: the toasts and dialogs are drawn in the app's own scope; a browser run reads them."""
    paths = {
        "note-cards-late.js": 1,  # one note, from its card
        "library-render.js": 2,  # the Library's menu: to the bin, and for good
        "library-create-skills.js": 1,  # the Library's selection
        "library-cards.js": 2,  # the binned note's reader, and Empty bin
        "library-selectbars.js": 1,  # selected boards
        "skills.js": 1,  # the Notes and Timeline selection
        "whiteboard-clipboard.js": 1,  # a board or map
    }
    for file, times in paths.items():
        assert (JS / file).read_text(encoding="utf-8").count("remindersStay(") >= times, file
