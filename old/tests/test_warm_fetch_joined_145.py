"""Source text: the lazy loader and the Library's warm, whose network effect needs a browser this suite does not run; what was measured in the app is below.

L-whiteboard-145: on the first Boards open the Library's doc warm (`libraryWarmDocEngine`) was still
fetching the documents bundle when the board gallery's `ensureModule` inserted the same url as a
script; the HTTP cache does not join an in-flight fetch to a script load, so the 300,775-byte gzip
bundle came down twice (CDP Network: both responses `fromDiskCache: false`). Now the insertion
waits for the warm's fetch and the script reads the disk cache (`fromDiskCache: true`).
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_a_script_waits_for_the_warm_fetch_of_its_bundle():
    text = (JS / "lazy-entries.js").read_text()
    body = text[text.index("function lazyFiles(files) {"):]
    body = body[: body.index("\n}\n")]
    assert "lazyFiles.warm.get(run.url)" in body
    assert body.index("Promise.all(warm).then(() => lazyFiles(files))") < body.index("lazyScript(run.url, 1)")


def test_the_warm_lists_each_fetch_while_it_is_in_flight():
    text = (JS / "lazy-entries.js").read_text()
    helper = text[text.index("lazyFiles.fetchWarm = "):]
    helper = helper[: helper.index("\n")]
    assert ".finally(() => lazyFiles.warm.delete(file))" in helper
    library = (JS / "library-contents-more.js").read_text()
    warm = library[library.index("function libraryWarmDocEngine() {"):]
    assert "Promise.all(bytes.map(lazyFiles.fetchWarm))" in warm
