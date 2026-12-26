"""Source text: the recorder, the sink and the palette row are browser code; the app run is scratchpad-driven (stubbed /voice).

Record a thought (L-general-708): a Quick access tile that records, transcribes and files.

It reuses the composer's dictation (`toggleDictation`, local Whisper) with a
sink in place of a text box, so there is one recorder, one meter and one
refusal path, and the saved note is filed in the background like Capture's.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.ai import help_chat

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_palette_row_is_a_choosable_tile_with_its_line_of_help():
    row = next(line for line in _read("app-features.js").splitlines() if "Record a thought" in line and 'label: "ph:' in line)
    assert 'quick: "record-thought"' in row and "about:" in row and "recordThought()" in row


def test_the_thought_goes_through_the_dictation_and_is_filed_in_the_background():
    src = _read("gesture-kit.js")
    body = src[src.index("async function recordThought") : src.index("//: The file's whole surface")]
    assert "toggleDictation(thoughtButton, thoughtSink)" in body
    save = src[src.index("async function saveThought") : src.index("async function recordThought")]
    assert "defer_filing: true" in save and "pushUndo(" in save and "toastAction(" in save
    assert "recordThought" in src.split("Object.assign(window,")[1]
    assert '"recordThought"' in _read("lazy-entries.js")


def test_an_empty_transcript_saves_nothing():
    src = _read("gesture-kit.js")
    save = src[src.index("async function saveThought") : src.index("async function recordThought")]
    assert "Nothing was heard" in save and save.index("Nothing was heard") < save.index('"/entries"')


def test_the_guide_says_where_it_is():
    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "record-thought")
    assert "Record a thought" in topic["body"] and "Edit quick access" in topic["body"]
    assert "record a thought" in topic["keywords"]
