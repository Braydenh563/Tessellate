"""`/` carries an ETag of the page it serves and answers a matching If-None-Match with a 304 (L-general-674).

The page was 127 KB gzipped on every load with `no-cache` and no validator, so a reload could never be a
304. The tag is the hash of the body as served (stamps and the LAN marker included), so an edited asset
changes it and a stale page is never confirmed."""

from __future__ import annotations

from tessellate.api import app as app_module


def test_the_page_has_a_validator_and_still_revalidates(client):
    first = client.get("/")
    assert first.status_code == 200
    assert first.headers["etag"].startswith('"') and first.headers["etag"].endswith('"')
    assert first.headers["cache-control"] == "no-cache"


def test_a_matching_tag_is_a_304_with_no_body(client):
    tag = client.get("/").headers["etag"]
    again = client.get("/", headers={"If-None-Match": tag})
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == tag
    assert again.headers["cache-control"] == "no-cache"
    listed = client.get("/", headers={"If-None-Match": f'"other", {tag}'})
    assert listed.status_code == 304


def test_another_tag_gets_the_whole_page(client):
    other = client.get("/", headers={"If-None-Match": '"not-this-build"'})
    assert other.status_code == 200
    assert len(other.content) > 10_000


def test_a_changed_page_changes_the_tag(client, monkeypatch):
    tag = client.get("/").headers["etag"]
    real = app_module.served_index_html
    monkeypatch.setattr(app_module, "served_index_html", lambda: real() + b"<!-- edited -->")
    moved = client.get("/", headers={"If-None-Match": tag})
    assert moved.status_code == 200
    assert moved.headers["etag"] != tag

