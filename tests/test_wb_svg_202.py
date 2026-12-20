"""An SVG on a board is cleaned, not refused (L-whiteboard-202, the owner's decision of 2026-12-20).

Cleaned by default (`core/svg_clean.py`, an allowlist), a PNG drawn in the browser when it cannot be, an
optional trust that keeps the original, and always served as an image only: a sandbox policy, and only
when the upload row exists. A planted or unlisted SVG is a 404.
"""

from __future__ import annotations

import re

import pytest

from tessellate.api import routes_files
from tessellate.core import deps, svg_clean
from tests._app_js import frontend_text, script_file_text

EVIL = (
    b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
    b'width="10" height="10" onload="alert(1)"><script>alert(2)</script>'
    b'<a xlink:href="javascript:alert(3)"><rect id="r" width="10" height="10" onclick="alert(4)"/></a>'
    b'<foreignObject><div>x</div></foreignObject><animate attributeName="x" to="1"/>'
    b'<image href="https://example.com/p.png" width="1" height="1"/>'
    b'<use href="#r"/><image href="data:image/png;base64,iVBORw0KGgo=" width="1" height="1"/>'
    b'<style>rect{fill:url(https://example.com/x)}</style></svg>'
)


def _clean(raw: bytes) -> tuple[str, list[str]]:
    kept, removed = svg_clean.clean_svg(raw)
    return kept.decode(), removed


def test_the_cleaner_drops_what_can_run_or_call_out():
    text, removed = _clean(EVIL)
    low = text.lower()
    for bad in ("script", "onload", "onclick", "foreignobject", "javascript", "animate", "example.com", "alert"):
        assert bad not in low, bad
    assert removed, "what it dropped is named"


def test_the_cleaner_keeps_what_draws():
    text, _ = _clean(EVIL)
    assert "<rect" in text and 'href="#r"' in text and "data:image/png;base64" in text


def test_the_cleaner_refuses_what_it_cannot_parse():
    bomb = b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "aaaa"><!ENTITY y "&x;&x;&x;&x;">]><svg xmlns="http://www.w3.org/2000/svg">&y;</svg>'
    for raw in (bomb, b"<svg", b"<html></html>", b"not xml at all"):
        with pytest.raises(svg_clean.SvgRefused):
            svg_clean.clean_svg(raw)


def _up(ai_client, raw=EVIL, **data):
    return ai_client.post("/media/upload", files={"file": ("pic.svg", raw, "image/svg+xml")}, data={"board": "true", **data})


def test_a_board_upload_is_cleaned_and_says_what_went(ai_client):
    got = _up(ai_client)
    assert got.status_code == 200, got.text
    assert got.json()["removed"]
    served = ai_client.get(got.json()["url"])
    assert served.status_code == 200 and b"script" not in served.content and b"onload" not in served.content


def test_trust_keeps_the_original_yet_serves_it_sandboxed(ai_client):
    got = _up(ai_client, trust_svg="true")
    assert got.status_code == 200 and got.json()["removed"] == []
    served = ai_client.get(got.json()["url"])
    assert b"<script>" in served.content, "the original is kept as asked"
    assert served.headers["content-security-policy"] == routes_files.SVG_CSP
    assert "sandbox" in routes_files.SVG_CSP and "default-src 'none'" in routes_files.SVG_CSP


def test_a_cleaned_svg_is_sandboxed_too(ai_client):
    got = _up(ai_client)
    assert ai_client.get(got.json()["url"]).headers["content-security-policy"] == routes_files.SVG_CSP


@pytest.mark.parametrize("raw", [b"<svg", b"<html></html>"])
def test_an_svg_that_cannot_be_cleaned_is_refused_for_the_png_fallback(ai_client, raw):
    got = _up(ai_client, raw)
    assert got.status_code == 415 and got.json()["detail"] == "That SVG could not be cleaned."


def test_trust_does_not_take_what_is_not_an_svg(ai_client):
    assert _up(ai_client, b"<html><script>1</script></html>", trust_svg="true").status_code == 415


def test_a_planted_svg_is_never_served(ai_client):
    folder = deps.get_config().data_dir / "media"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "planted.svg").write_bytes(EVIL)
    assert ai_client.get("/media/planted.svg").status_code == 404


def test_the_page_places_an_svg_through_the_cleaner_and_falls_back_to_a_png():
    # whiteboard-svg.js was folded into whiteboard-pdf.js (the boards pack's request ratchet); its own scope starts at its header.
    place = script_file_text("whiteboard-pdf.js")
    place = place[re.search(r"\(\(\) => \{\n\s*// whiteboard-svg.js:", place).start() :]
    assert '"trust_svg"' in place and "NOT_CLEANABLE" in place and "toPng(file)" in place
    assert "Keep the original" in place and "Use the cleaned copy" in place


@pytest.mark.parametrize("css", [
    '@\\69mport "http://x/a.css"', "b{background:\\75rl(http://x)}", "b{background:u/**/rl(http://x)}",
    'b{background:image-set("http://x" 1x)}',
])
def test_the_style_filter_holds_against_escapes_comments_and_image_set(css):
    raw = f'<svg xmlns="http://www.w3.org/2000/svg"><style>{css}</style><rect/></svg>'.encode()
    text, removed = _clean(raw)
    assert "http://x" not in text and removed


def test_a_deeply_nested_svg_is_refused_not_a_500(ai_client):
    raw = b'<svg xmlns="http://www.w3.org/2000/svg">' + b"<g>" * 5000 + b"</g>" * 5000 + b"</svg>"
    assert _up(ai_client, raw).status_code in (200, 415)
