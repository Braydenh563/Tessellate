"""Source text: the toast follows a browser download, which no node test performs; the single call site is what is kept.

L-graph-106 (deep audit graph 2026-12-19, G-10): Export as PNG said the same
thing twice, "Downloaded graph.png to your browser's downloads." from `saveFile`
and then "Graph exported as PNG." from its caller. `saveFile` is the one voice
for a saved file: it names the file and where it went, records the notification,
and on a failure says so and returns null, so a caller's "exported" after it was
a repeat at best and untrue at worst."""

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_no_caller_repeats_the_save_with_an_exported_toast():
    repeats = []
    for path in sorted(JS.glob("*.js")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for n, line in enumerate(lines[:-1]):
            if "await saveFile(" in line and re.search(r'^\s*toast\("[^"]*\bexported\b[^"]*"\);', lines[n + 1]):
                repeats.append(f"{path.name}:{n + 2}")
    assert not repeats, repeats


def test_save_file_itself_confirms_on_both_paths():
    body = (JS / "skills.js").read_text(encoding="utf-8")
    start = body.index("async function saveFile(")
    body = body[start : body.index("\n}\n", start)]
    #: The desktop's toast is `saveFile.tell`, shared with the print dialog, just above.
    assert "saveFile.tell(saved);" in body
    tell = (JS / "skills.js").read_text(encoding="utf-8").split("saveFile.tell = (saved) => {", 1)[1].split("\n};", 1)[0]
    assert "toastAction(`Saved to ${saved.path}`" in tell
    assert "Downloaded ${filename} to your browser's downloads" in body
