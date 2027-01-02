"""A form that stood open sends only what it changed, so what changed under it stays (frontend/js/edit-merge.js)."""

from __future__ import annotations

from tests import _js_run

SOURCE = _js_run.whole("edit-merge.js")
STANDS = """
globalThis.window = globalThis;
const asked = [];
let answers = [];
globalThis.clipText = (text) => text;
globalThis.confirmDialog = async (words) => { asked.push(words); return answers.shift(); };
"""
PHONE = "{kind:'phone', label:'', value:'0400 111 222'}"
MAIL = "{kind:'email', label:'Work', value:'sam@example.com'}"


def merged(base: str, now: str, mine: str) -> dict:
    return _js_run.run(SOURCE, STANDS, f"return editMerge({base}, {now}, {mine});")


def test_a_field_the_form_left_alone_is_not_sent():
    said = merged("{title:'', note:'a'}", "{title:'The page itself', note:'a'}", "{title:'', note:'b'}")
    assert said == {"changes": {"note": "b"}, "clashes": []}


def test_nothing_changed_sends_nothing():
    base = f"{{name:'Sam', description:null, details:[{PHONE}]}}"
    said = merged(base, base, "{name:'Sam ', description:'', details:[{kind:'phone', value:'0400 111 222'}]}")
    assert said == {"changes": {}, "clashes": []}


def test_a_list_changed_on_both_sides_keeps_both_changes():
    said = merged(
        f"{{details:[{PHONE}]}}",
        f"{{details:[{PHONE}, {MAIL}]}}",
        "{details:[{kind:'phone', label:'Home', value:'0400 111 222'}]}",
    )
    assert [d["value"] for d in said["changes"]["details"]] == ["0400 111 222", "sam@example.com"]
    assert said["changes"]["details"][0]["label"] == "Home"


def test_the_same_tag_added_twice_is_one_and_a_removed_one_goes():
    said = merged("{tags:['a','b']}", "{tags:['a','b','c']}", "{tags:['b','c','d']}")
    assert said["changes"]["tags"] == ["b", "c", "d"]


def test_an_order_changed_only_here_is_kept():
    said = merged("{tags:['a','b']}", "{tags:['a','b']}", "{tags:['b','a']}")
    assert said["changes"]["tags"] == ["b", "a"]


def test_a_line_reworded_here_and_taken_out_there_stays_out():
    said = merged("{tags:['a','b']}", "{tags:['b','c']}", "{tags:['A2','b']}")
    assert said["changes"]["tags"] == ["b", "c"]


def test_undo_and_redo_keep_what_came_since():
    said = _js_run.run(SOURCE, STANDS, """
      let kept = {tags: ['a', 'later'], note: 'since'};
      globalThis.apiJson = async (path, init) => { if (init) kept = {...kept, ...JSON.parse(init.body)}; return kept; };
      await editMerge.turn('/b/1', 'PUT', {tags: ['a'], note: 'mine'}, {tags: [], note: 'before'});
      return kept;""")
    assert said == {"tags": ["later"], "note": "since"}


def test_the_same_words_changed_twice_are_asked_about():
    ask = "return [await editMerge.settle({note:'a'}, {note:'theirs'}, {note:'mine'}, {note:'The note'}), asked];"
    for answer, sent in (("true", {"note": "mine"}), ("'alt'", {}), ("false", None), ("undefined", None)):
        said, asked = _js_run.run(SOURCE, STANDS, f"answers = [{answer}]; {ask}")
        assert said == sent
        assert asked == ["The note changed while you were editing.\n\nIt now says “theirs”."]


def test_undo_puts_back_the_changed_fields_only():
    said = _js_run.run(SOURCE, STANDS, "return editMerge.before({title:'T', note:null, tags:['a']}, {note:'b', tags:['c']});")
    assert said == {"note": "", "tags": ["a"]}


def test_one_bookmark_is_read_on_its_own(client):
    made = client.post("/bookmarks", json={"url": "https://example.com/a", "title": "A", "tags": ["x"]}).json()
    said = client.get(f"/bookmarks/{made['id']}")
    assert said.status_code == 200 and said.json()["title"] == "A" and said.json()["tags"] == ["x"]
    missing = client.get("/bookmarks/9999")
    assert missing.status_code == 404
    exported = client.get("/bookmarks/export")
    assert exported.status_code == 200
