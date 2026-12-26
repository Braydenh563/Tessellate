"""A key in Filter notes draws the list once, and the index's answer rebuilds no card (audit 1222 c3, row 34).

The box drew the rows with its own match and handed every card back; then the index's answer for the same words drew
the list again with every card built afresh, though it nearly always named the same notes. Counted, never timed.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, with_pieces

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _engine() -> str:
    text = with_pieces("notes-list.js")
    late = re.search(r"^noteEngine\.bodyAnswered = .*?^\};\n", frontend_text("notes-list-late.js"), re.M | re.S)
    return re.search(r"^const noteEngine = \{.*?^\};\n", text, re.M | re.S).group(0) + late.group(0)


def _fold() -> str:
    text = with_pieces("notes-list-load.js") + with_pieces("notes-list.js")
    return "\n".join(re.search(p, text, re.M | re.S).group(0) for p in (r"^const _noteFolds =.*?;\n", r"^function noteFold\(.*?^\}\n", r"^function foldText\(.*?^\}\n"))


def _node(body: str):
    done = subprocess.run(["node", "-e", body], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _answer(served: list[int], stale: bool = False) -> dict:
    """What the list does when the index answers `served` for a word whose own match is notes 1 and 2."""
    return _node(f"""
const draws = [];
function renderEntries() {{ draws.push(Boolean(renderEntries.typed)); noteEngine.shown = libraryVisibleRows(); }}
renderEntries.again = () => {{ renderEntries.typed = true; renderEntries(); renderEntries.typed = false; }};
let noteSearchCorrectionShown = false;
const list = {{ dataset: {{ stale: {json.dumps("1" if stale else "")} }} }};
const $ = () => list;
const clipFor = (_, text) => text;
const apiJson = async () => ({{ ids: {json.dumps(served)} }});
const rows = [1, 2, 3].map((id) => ({{ id }}));
const query = {{ words: ["note"], phrases: [], exclude: [] }};
{_engine()}
function libraryVisibleRows() {{ const ids = noteEngine.bodyIds(query); return rows.filter((e) => e.id < 3 || ids?.has(e.id)); }}
renderEntries.again();
draws.length = 0;
setTimeout(() => process.stdout.write(JSON.stringify({{ draws, shown: noteEngine.shown.map((e) => e.id) }})), 5);
""")


@needs_node
def test_an_answer_that_names_the_same_notes_draws_nothing():
    assert _answer([1, 2]) == {"draws": [], "shown": [1, 2]}


@needs_node
def test_an_answer_with_another_note_draws_once_and_hands_the_cards_back():
    # `true`: a typed draw, the one that reuses the rows on screen (`noteWindow.reuseBegin`).
    assert _answer([1, 3]) == {"draws": [True], "shown": [1, 2, 3]}


@needs_node
def test_a_list_owed_a_draw_still_gets_it():
    assert _answer([1, 2], stale=True)["draws"] == [True]


@needs_node
def test_a_notes_words_are_folded_without_joining_its_text_again():
    out = _node(f"""
{_fold()}
const note = {{ content: "Apple pie", tags: ["Fruit"], category: "Food" }};
const first = noteFold(note);
const same = noteFold(note) === first;
note.content = "Plum";
const edited = noteFold(note).content;
note.is_private = true;
process.stdout.write(JSON.stringify({{ same, edited, hidden: noteFold(note).content, inKey: first.key.includes("Apple") }}));
""")
    assert out == {"same": True, "edited": "plum", "hidden": "", "inKey": False}


@needs_node
def test_the_question_for_the_index_is_put_together_once_a_query_not_once_a_note():
    out = _node(f"""
let reads = 0;
const renderEntries = () => {{}};
const clipFor = (_, text) => text;
const apiJson = () => new Promise(() => {{}});
{_engine()}
const query = {{ get words() {{ reads += 1; return ["note"]; }}, phrases: [], exclude: [] }};
for (let i = 0; i < 100; i++) noteEngine.bodyIds(query);
process.stdout.write(JSON.stringify({{ reads, pending: noteEngine.body.pending }}));
""")
    assert out == {"reads": 1, "pending": "note"}


def test_every_redraw_for_a_query_hands_the_cards_back():
    """Source text: the box, the index's answers and a corrected spelling share the one typed redraw."""
    assert "renderEntries.again();" in frontend_text("settings-wiring.js").split("noteSearchDebounceTimeout = setTimeout(", 1)[1].split("}, 150);", 1)[0]
    why = frontend_text("notes-lazy.js").split("async function refreshNoteSearchWhy() {", 1)[1].split("\n}\n", 1)[0]
    assert "renderEntries.again();" in why and "renderEntries();" not in why


@needs_node
def test_the_cards_of_one_read_are_fitted_together():
    # Each card was fitted as its offers landed: a layout a card, between one card's writes and the next one's.
    text = with_pieces("note-cards-late.js")
    rest = "\n".join(re.search(p, text, re.M | re.S).group(0) for p in (r"^answerFilingOffer\.late = .*?^\};\n", r"^answerFilingOffer\.rest = .*?^\};\n", r"^Object\.assign\(answerFilingOffer\.rest, \{.*?^\}\);\n"))
    out = _node(f"""
const fits = [];
const fitNoteMetas = (metas) => fits.push(metas.length);
const pageArrives = {{ soon: (_, work) => work }}, $ = () => null;
const REFRESH_ENTRIES_MAX = 100;
const noteWindow = {{ items: [] }};
const document = {{ createDocumentFragment: () => ({{ childElementCount: 0 }}) }};
const answerFilingOffer = {{ chips: (entry, chips) => {{ chips.childElementCount = entry.filing_offer; }} }};
const apiJson = async () => [1, 2, 3].map((id) => ({{ id, links: [], filing_offer: id === 2 ? 0 : 1 }}));
{rest}
for (const id of [1, 2, 3]) {{
  const entry = {{ id, trimmed: true }};
  const meta = {{ querySelectorAll: () => [{{ after() {{}} }}] }};
  answerFilingOffer.rest(entry, () => answerFilingOffer.late(entry, meta, true, {{}}));
}}
setTimeout(() => process.stdout.write(JSON.stringify(fits)), 20);
""")
    assert out == [2]
