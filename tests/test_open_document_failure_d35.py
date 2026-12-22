"""Audit 1028 D35: a document that cannot be fetched says so and the list
goes back to the document still on screen, instead of returning silently."""
from tests._app_js import documents_text


def test_a_failed_fetch_toasts_and_repaints_the_list() -> None:
    text = documents_text()
    start = text.index("async function openDocument(id)")
    body = text[start : start + 4000]
    #: The fetch starts before the editor bundle (`early`) and is awaited after it; the failure check still follows the awaited result.
    fetch = body.index("const doc = await (early || get())")
    after = body[fetch : fetch + 600]
    #: `"gone"` is a document deleted elsewhere: `docOpenFailed` says which of the two it was.
    assert 'if (!doc || doc === "gone") {' in after
    assert "docOpenFailed(doc, id);" in after and "renderDocList()" in after
    failed = text[text.index("function docOpenFailed(") :][:1200]
    assert "toast" in failed
    assert "if (!doc || seq" not in after
