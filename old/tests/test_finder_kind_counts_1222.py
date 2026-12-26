"""Source text: the counting runs in node here, but the two places that call it sit inside the finder's search and the
quick-add reader, which need the whole page and a server, so those lines are read.

Find anything's kind chips count the words in the box, and a borrowed kind goes back (bug hunt 2026-12-22).

"harbor" searched with the Notes chip on read "Notes 0" over "10 results", and More greyed the Documents and Boards that
matched: the counts were only taken from an unfiltered search. And the kind another page asked for (the editor's
Ctrl+Shift+F, a "find ..." sentence) stayed on for every later search from the status bar or the palette."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

HARNESS = """
const asked = [];
let finderKind = "", finderCounts = {}, finderState = {};
const finderActions = () => [{ kind: "action" }];
const apiJson = (url) => { asked.push(url); return Promise.resolve({ hits: [{ kind: "note" }, { kind: "board" }], more: false, counts: { note: 9, board: 2, map: 0 } }); };
KINDS;
(async () => {
  const k = finderState.kinds, out = {};
  finderKind = k.openKind("note");
  const whole = await k.wholeFor("harbor", "&kind=note", "/all");
  k.tally("harbor", whole);
  out.counts = finderCounts;
  out.again = await k.wholeFor("harbor", "&kind=note", "/all");
  k.tally("harbor", null);
  out.kept = finderCounts === out.counts;
  out.unfiltered = await k.wholeFor("other", "", "/all");
  finderCounts = {};
  out.emptied = Boolean(await k.wholeFor("harbor", "&kind=note", "/all"));
  out.asked = asked.length;
  out.lent = [finderKind, (finderKind = k.openKind(undefined))];
  finderKind = k.openKind("document");
  k.picked(); finderKind = "image";
  out.pressed = k.openKind(undefined);
  out.told = k.openKind("");
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_chips_count_these_words_and_a_borrowed_kind_goes_back():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    source = (
        (JS_DIR / "search-kinds.js").read_text(encoding="utf-8").split("// search-filters.js:")[0]
    )
    ran = subprocess.run(
        ["node", "-e", HARNESS.replace("KINDS;", source)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert ran.returncode == 0, ran.stderr
    out = json.loads(ran.stdout)
    assert out["counts"] == {"note": 1, "board": 1, "map": 0, "action": 1}
    assert out["again"] is None and out["kept"], "the same words are not counted twice"
    assert out["unfiltered"] is None, "with no kind on, the search itself is the count"
    assert out["emptied"] and out["asked"] == 2, "a box emptied and typed in again counts again"
    assert out["lent"] == ["note", ""], "the next plain opening searches everything"
    assert out["pressed"] == "image" and out["told"] == "", (
        "a chip the person pressed stays pressed"
    )


def test_the_search_counts_beside_a_filtered_page():
    search = frontend_text("search.js")
    assert "finderState.kinds.wholeFor(query, kindParam," in search
    assert "finderState.kinds.tally(query, whole || (kindParam ? null : body));" in search
    assert "if (whole || !kindParam) await ensureModule" in search, (
        "the actions are counted with the palette loaded"
    )
    assert "finderKind = finderState.kinds.openKind(opts.kind);" in search


def test_find_anything_typed_in_the_palette_is_the_command():
    assert r"!/^(any|every)thing$/i.test(read.about)" in frontend_text("quickadd.js")
