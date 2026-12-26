"""An SVG on a board goes its own way (L-whiteboard-143, replaced by L-whiteboard-202).

L-whiteboard-143 said so in words that fit the refusal; the owner then decided an SVG is placed:
cleaned by the server, a PNG when it cannot be (see `test_wb_svg_202.py`). What stays here is that
the refusal text is gone for an SVG, a non-picture still gets the generic line, and a PNG still goes
up as before.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'


def test_the_upload_route_takes_a_board_svg_and_still_names_other_refusals(ai_client) -> None:
    res = ai_client.post("/media/upload", data={"board": "true"}, files={"file": ("logo.SVG", SVG, "image/svg+xml")})
    assert res.status_code == 200, res.text
    other = ai_client.post("/media/upload", files={"file": ("notes.txt", b"x", "text/plain")})
    assert other.status_code == 415 and other.json()["detail"].startswith("Only images, PDFs")


def _place(name: str, kind: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    text = frontend_text("whiteboard-pointer-more.js")
    fn = re.search(r"^( *)async function wbPlaceUploadedImage\(.*?^\1}\n", text, re.MULTILINE | re.DOTALL)
    assert fn, "wbPlaceUploadedImage is gone"
    refusal = re.search(r"^( *)function wbPictureRefusal\(.*?^\1}\n", text, re.MULTILINE | re.DOTALL)
    assert refusal, "wbPictureRefusal is gone"
    door = re.search(r"^ *const wbIsSvg = .*\n *const wbPlaceSvgFile = .*\n", text, re.MULTILINE)
    assert door, "the svg door is gone"
    #: The refusal words live in their own helper, run with the placer (the placer stays short enough for test_board_only_media's window).
    refusal = re.search(r"^( *)function wbPictureRefusal\(.*?^\1}\n", text, re.MULTILINE | re.DOTALL)
    assert refusal, "wbPictureRefusal is gone"
    script = (
        "const said = []; let sent = 0; let svg = 0; const toast = (m, kind) => said.push([m, kind]);\n"
        "const wbFmtState = { svg: { place: async () => { svg += 1; } } }; const wbPictureCap = 1e9; const wbPictureTooBig = () => {}; const authHeaders = () => ({});\n"
        "const wbPictureAltFromName = () => ''; const heldFilesKeep = (slot, file, send) => send();\n"
        "class FormData { append() {} }\n"
        "const apiJson = async () => { sent += 1; return { url: '/media/x.png' }; }; const wbPlaceImageUrl = async () => {};\n"
        + door.group(0)
        + refusal.group(0)
        + fn.group(0)
        + f"wbPlaceUploadedImage({{ name: {json.dumps(name)}, type: {json.dumps(kind)}, size: 10 }}, 0, 0)"
        ".then(() => console.log(JSON.stringify({ said, sent, svg })));\n"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


@pytest.mark.parametrize(("name", "kind"), [("logo.svg", "image/svg+xml"), ("LOGO.SVG", ""), ("pasted-picture.svg", "image/svg+xml")])
def test_an_svg_goes_to_the_svg_path_and_is_not_refused(name: str, kind: str) -> None:
    assert _place(name, kind) == {"said": [], "sent": 0, "svg": 1}


def test_a_png_still_goes_up() -> None:
    assert _place("shot.png", "image/png") == {"said": [], "sent": 1, "svg": 0}


def test_the_old_refusal_text_is_gone() -> None:
    assert "An SVG cannot be placed as a picture" not in frontend_text("whiteboard-pointer-more.js")
