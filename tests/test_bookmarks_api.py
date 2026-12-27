"""Bookmarks: saved links to somewhere outside the notebook (§30)."""

from __future__ import annotations

import pytest


def test_create_and_list_bookmark(client):
    created = client.post(
        "/bookmarks", json={"url": "example.com", "title": "Example", "note": "handy"}
    ).json()
    assert created["url"] == "https://example.com"
    assert created["title"] == "Example"
    assert created["pinned"] is False

    listed = client.get("/bookmarks").json()
    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]


def test_a_scheme_already_present_is_left_alone(client):
    created = client.post("/bookmarks", json={"url": "http://example.com/path"}).json()
    assert created["url"] == "http://example.com/path"


def test_blank_url_is_rejected(client):
    response = client.post("/bookmarks", json={"url": "   "})
    assert response.status_code == 422


def test_a_javascript_scheme_is_rejected_not_stored(client):
    """INBOX 310, finding 3: `_normalise_url` used to only prepend
    `https://` when a URL had *no* scheme, so `javascript:` passed through
    unchanged and was stored as typed. The 422 must name the allowed
    schemes, and nothing must have been written."""
    response = client.post("/bookmarks", json={"url": "javascript:alert(1)"})
    assert response.status_code == 422
    assert "http:" in response.json()["detail"]
    assert "mailto:" in response.json()["detail"]
    assert client.get("/bookmarks").json() == []


def test_disallowed_schemes_are_rejected_on_update_too(client):
    created = client.post("/bookmarks", json={"url": "a.com"}).json()
    for bad in ("javascript:alert(1)", "data:text/html,<script>1</script>", "vbscript:x"):
        response = client.put(f"/bookmarks/{created['id']}", json={"url": bad})
        assert response.status_code == 422, bad
    # The original, safe URL is still what's stored.
    assert client.get("/bookmarks").json()[0]["url"] == "https://a.com"


def test_mailto_and_tel_schemes_are_allowed(client):
    mail = client.post("/bookmarks", json={"url": "mailto:me@example.com"}).json()
    assert mail["url"] == "mailto:me@example.com"
    tel = client.post("/bookmarks", json={"url": "tel:+15551234567"}).json()
    assert tel["url"] == "tel:+15551234567"


def test_pinned_bookmarks_sort_first(client):
    a = client.post("/bookmarks", json={"url": "a.com"}).json()
    b = client.post("/bookmarks", json={"url": "b.com"}).json()
    client.put(f"/bookmarks/{a['id']}", json={"pinned": True})

    listed = client.get("/bookmarks").json()
    assert listed[0]["id"] == a["id"]
    assert listed[1]["id"] == b["id"]


def test_paging_keeps_pinned_first_across_pages(client):
    """The order is applied before the page is cut, so pinned links are first
    globally and the pages tile that one order: a pinned link saved long ago
    is on page one, not on the page its age would put it on, and no link is
    repeated or dropped between pages."""
    made = [client.post("/bookmarks", json={"url": f"site{i}.com"}).json() for i in range(7)]
    for old in (made[0], made[1]):
        client.put(f"/bookmarks/{old['id']}", json={"pinned": True})

    whole = [b["id"] for b in client.get("/bookmarks?limit=50").json()]
    paged = []
    for offset in range(0, 7, 2):
        paged += [b["id"] for b in client.get(f"/bookmarks?limit=2&offset={offset}").json()]
    assert paged == whole
    assert len(set(paged)) == 7
    assert set(paged[:2]) == {made[0]["id"], made[1]["id"]}
    # Then the unpinned ones, newest first.
    assert paged[2:] == [m["id"] for m in reversed(made[2:])]


def test_update_bookmark_fields(client):
    created = client.post("/bookmarks", json={"url": "a.com", "title": "Old"}).json()
    updated = client.put(
        f"/bookmarks/{created['id']}", json={"title": "New", "note": "updated note"}
    ).json()
    assert updated["title"] == "New"
    assert updated["note"] == "updated note"
    assert updated["url"] == "https://a.com"  # untouched


def test_delete_bookmark(client):
    created = client.post("/bookmarks", json={"url": "a.com"}).json()
    response = client.delete(f"/bookmarks/{created['id']}")
    assert response.json() == {"deleted": True}
    remaining = client.get("/bookmarks")
    assert remaining.json() == []


def test_update_missing_bookmark_is_404(client):
    response = client.put("/bookmarks/999999", json={"title": "x"})
    assert response.status_code == 404


def test_delete_missing_bookmark_is_404(client):
    response = client.delete("/bookmarks/999999")
    assert response.status_code == 404


def test_group_name_roundtrips(client):
    created = client.post(
        "/bookmarks", json={"url": "a.com", "group_name": "Work/Reading"}
    ).json()
    assert created["group_name"] == "Work/Reading"
    updated = client.put(
        f"/bookmarks/{created['id']}", json={"group_name": "Personal"}
    ).json()
    assert updated["group_name"] == "Personal"


def test_creating_a_duplicate_url_warns_but_still_creates(client):
    first = client.post("/bookmarks", json={"url": "dup.com"}).json()
    assert "duplicate_of" not in first

    second = client.post("/bookmarks", json={"url": "dup.com"}).json()
    assert second["duplicate_of"] == first["id"]
    assert second["id"] != first["id"]
    assert len(client.get("/bookmarks").json()) == 2


def test_a_normalised_duplicate_is_still_caught(client):
    # "dup.com" and "http://dup.com" normalise to the exact same stored URL
    # (https://dup.com), so this has to compare post-normalisation.
    first = client.post("/bookmarks", json={"url": "https://dup.com"}).json()
    second = client.post("/bookmarks", json={"url": "dup.com"}).json()
    assert second["duplicate_of"] == first["id"]


@pytest.mark.parametrize(
    "second",
    ["example.com/docs", "https://example.com/docs/", "HTTPS://Example.COM/docs", "http://example.com/docs", "https://www.example.com/docs", "https://example.com/docs#part", "https://example.com/docs?utm_source=x"],
)
def test_the_same_page_typed_another_way_is_a_duplicate(client, second):
    """Audit: a missing https://, a trailing slash, www or the host's case made a second bookmark with no warning."""
    first = client.post("/bookmarks", json={"url": "https://example.com/docs"}).json()
    made = client.post("/bookmarks", json={"url": second}).json()
    assert made.get("duplicate_of") == first["id"]


@pytest.mark.parametrize("other", ["https://example.com/Docs", "https://example.com/docs?page=2", "https://example.org/docs", "https://example.com:8443/docs"])
def test_a_different_page_is_not_a_duplicate(client, other):
    client.post("/bookmarks", json={"url": "https://example.com/docs"})
    made = client.post("/bookmarks", json={"url": other}).json()
    assert "duplicate_of" not in made
