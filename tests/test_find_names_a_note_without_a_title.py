"""What Find says about a note that never wrote a title (a tester, Ctrl+P).

Its first line stood in as a title with its `[[link]]` brackets on, and the row said
"matched the title" of a note that has none.
"""

from tests.test_search_engine import _note


def test_a_note_with_no_heading_is_named_plainly_and_never_said_to_have_a_title(session):
    from tessellate.search import engine

    _note(session, "see [[Trip to Skye]] and the ferry\n\nbook it early")
    hit = engine.search(session, "ferry", ctx=None)[0]
    assert hit.title == "see Trip to Skye and the ferry"
    assert hit.explain == ["matched the first line"]


def test_a_note_with_a_heading_still_matches_its_title(session):
    from tessellate.search import engine

    _note(session, "# Ferry times\n\nbook it early")
    hit = engine.search(session, "ferry", ctx=None)[0]
    assert (hit.title, hit.explain) == ("Ferry times", ["matched the title"])
