"""An SVG dropped on a board is refused in words that fit it (L-whiteboard-143).

The board's file picker takes `image/*`, an SVG is an image, and the server answered 415 with
"Only images, PDFs and MP4 or WebM video can be dropped in here", which contradicts itself.
The board now says what an SVG is to it before anything is sent, and the upload route has the
SVG case in its own refusal for every other caller. Placing an SVG is a separate call
(L-whiteboard-183).
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'


def test_the_upload_route_names_the_svg_case(ai_client) -> None:
    res = ai_client.post("/media/upload", data={"board": "true"}, files={"file": ("logo.SVG", SVG, "image/svg+xml")})
    assert res.status_code == 415
    detail = res.json()["detail"]
    assert detail.startswith("An SVG cannot be placed as a picture.") and "Only images" not in detail
    other = ai_client.post("/media/upload", files={"file": ("notes.txt", b"x", "text/plain")})
    assert other.status_code == 415 and other.json()["detail"].startswith("Only images, PDFs")


def _place(name: str, kind: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = frontend_text("whiteboard-pointer-more.js")
    fn = re.search(r"^( *)async function wbPlaceUploadedImage\(.*?^\1}\n", text, re.MULTILINE | re.DOTALL)
    assert fn, "wbPlaceUploadedImage is gone"
    #: The refusal words live in their own helper, run with the placer (the placer stays short enough for test_board_only_media's window).
    refusal = re.search(r"^( *)function wbPictureRefusal\(.*?^\1}\n", text, re.MULTILINE | re.DOTALL)
    assert refusal, "wbPictureRefusal is gone"
    script = (
        "const said = []; let sent = 0; const toast = (m, kind) => said.push([m, kind]);\n"
        "const wbFmtState = {}; const wbPictureCap = 1e9; const wbPictureTooBig = () => {}; const authHeaders = () => ({});\n"
        "class FormData { append() {} }\n"
        "const apiJson = async () => { sent += 1; return { url: '/media/x.png' }; }; const wbPlaceImageUrl = async () => {};\n"
        + refusal.group(0)
        + fn.group(0)
        + f"wbPlaceUploadedImage({{ name: {json.dumps(name)}, type: {json.dumps(kind)}, size: 10 }}, 0, 0)"
        ".then(() => console.log(JSON.stringify({ said, sent })));\n"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


@pytest.mark.parametrize(("name", "kind"), [("logo.svg", "image/svg+xml"), ("LOGO.SVG", ""), ("pasted-picture.svg", "image/svg+xml")])
def test_the_board_says_what_an_svg_is_to_it_and_sends_nothing(name: str, kind: str) -> None:
    out = _place(name, kind)
    assert out["sent"] == 0
    assert out["said"] == [["An SVG cannot be placed as a picture. Save it as a PNG first, or bring in one this app exported from Insert, Diagram.", "info"]]


def test_a_png_still_goes_up() -> None:
    assert _place("shot.png", "image/png") == {"said": [], "sent": 1}
