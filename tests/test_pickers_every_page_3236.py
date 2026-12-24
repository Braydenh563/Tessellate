"""L-general-3236: a picker asked a paged list once, so nothing past the newest 200 could be picked."""

import pytest

from tests._app_js import frontend_text


@pytest.mark.parametrize(
    ("script", "path"),
    [("lightbox-actions.js", "/media"), ("documents-links-panels.js", "/bookmarks"), ("documents-subpages.js", "/documents")],
)
def test_the_picker_reads_every_page(script, path):
    js = frontend_text(script)
    assert f'apiPagedList("{path}", 200' in js and f'apiJson("{path}")' not in js and f'apiJson("{path}", {{ silent' not in js


@pytest.mark.parametrize("path", ["/media", "/bookmarks", "/documents"])
def test_the_list_says_how_many_there_are(client, path):
    assert "x-total-count" in client.get(f"{path}?limit=1").headers
