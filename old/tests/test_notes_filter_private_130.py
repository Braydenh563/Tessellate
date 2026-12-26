"""The Notes filter reads no private note's text (L-general-130)."""

from tests._js_run import function, run


def test_notes_filter_ignores_private_bodies():
    """An unlocked private note's words are in the row; the box over the list may still not answer to them."""
    fold = """const note = (is_private) => noteFold({ is_private, content: "Diagnosis", tags: ["Health"], category: "Home" });
      return [note(false), note(true)].map((f) => [f.content, f.haystack.trim()]);"""
    stands = "const _noteFolds = new WeakMap(); const foldText = (t) => t.toLowerCase();"
    assert run(function("notes-list-load.js", "noteFold"), stands, fold) == [["diagnosis", "diagnosis health"], ["", "health"]]
