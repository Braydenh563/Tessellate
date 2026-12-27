"""L-general-12201 (and 10051): a note deleted for good says what becomes of its reminders first. A bin takes them with it and
says so on its own notice (`test_binned_note_reminders.py`), so the old "stay set" on a bin is gone."""

from tests._js_run import JS, function, run

SAY = function("item-words.js", "remindersStay")
STANDS = """
const asked = [];
let answer = {};
const REFERENCE_COUNTS_BATCH = 60;
const apiJson = async (url) => { asked.push(url); if (!answer) throw new Error("off");
  return { counts: Object.fromEntries(url.split("&ids=")[1].split(",").map((id) => [id, answer[id] || 0])) }; };
"""


def said(counts: str, call: str) -> str:
    return run(SAY, STANDS, f"answer = {counts}; return await {call};")


def test_one_note_and_its_reminders() -> None:
    assert said("{1: 1}", "remindersStay([1])") == " Its reminder stays set, no longer linked to the note."
    assert said("{1: 3}", "remindersStay([1])") == " Its 3 reminders stay set, no longer linked to the note."
    assert said("{}", "remindersStay([1])") == ""


def test_many_notes_are_added_up_and_asked_in_batches() -> None:
    ids = "Array.from({length: 130}, (_, i) => i + 1)"
    assert said("{1: 1, 70: 2, 130: 1}", f"remindersStay({ids})") == " Their 4 reminders stay set, no longer linked to a note."
    assert run(SAY, STANDS, f"await remindersStay({ids}); return asked.length;") == 3
    assert said("{2: 1}", "remindersStay([1, 2])") == " Their reminder stays set, no longer linked to a note."


def test_a_binned_notes_reminders_are_counted_for_the_warning(client) -> None:
    note = client.post("/entries", json={"content": "Pay the plumber"}).json()["id"]
    client.post("/reminders", json={"text": "Pay", "due_at": "2030-01-01T09:00:00", "entry_id": note})
    client.delete(f"/entries/{note}")
    plain = client.get(f"/reminders/counts?ids={note}").json()["counts"][str(note)]
    warned = client.get(f"/reminders/counts?binned=true&ids={note}").json()["counts"][str(note)]
    assert (plain, warned) == (0, 1)


def test_nothing_to_ask_and_a_failed_count_say_nothing() -> None:
    assert said("{1: 1}", "remindersStay([])") == ""
    assert said("null", "remindersStay([1])") == ""


def test_every_path_that_purges_notes_asks() -> None:
    """Source text: the dialogs are drawn in the app's own scope; a browser run reads them."""
    paths = {
        "library-render.js": 1,  # the Library's menu
        "library-create-skills.js": 1,  # the Library's selection
        "library-cards.js": 2,  # the binned note's reader, and Empty bin
    }
    for file, times in paths.items():
        assert (JS / file).read_text(encoding="utf-8").count("remindersStay(") >= times, file
