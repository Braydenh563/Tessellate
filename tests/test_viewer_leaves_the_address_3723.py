"""A picture opened by its own address is left when the viewer closes (L-general-3723).

Measured in the browser before: a typed address and a reload both kept `#/library/image/1` in the bar after Escape,
and the next reload opened the picture again.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _text(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _closed(address: str, entry: dict | None) -> list:
    router = _text("router.js")
    close = router[router.index("  routerGo.itemClosed = () => {") :]
    close = close[: close.index("\n  };\n") + 5]
    script = f"""
      const said = [], routerGo = {{}}, entry = {json.dumps(entry)};
      const tabHistory = {{ stack: entry ? [entry] : [], index: entry ? 0 : -1 }};
      const location = {{ hash: {json.dumps(address)}, pathname: "/", search: "" }};
      const history = {{ state: {{ depth: 2 }}, replaceState: (state, _, to) => said.push(state, to) }};
      const routeHash = (e) => "#/" + e.tab, routerPaintTitle = () => {{}};
      {close}
      routerGo.itemClosed(); console.log(JSON.stringify(said));"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("word", ["image", "file", "recording"])
def test_the_address_goes_back_to_the_view_under_the_viewer(word: str):
    assert _closed(f"#/library/{word}/7", {"tab": "library", "navId": 4}) == [{"navId": 4, "depth": 2}, "/#/library"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_any_other_address_is_left_alone():
    assert _closed("#/notes/7", {"tab": "notes"}) == []
    assert _closed("#/library/board/7", {"tab": "library"}) == []
    assert _closed("#/library/image/7", None) == []


def test_only_a_viewer_that_really_closes_says_so():
    assert "if (swapped !== true) routerGo.itemClosed();" in _text("lightbox-keys.js")
    assert "LightboxParts.open.close?.(true);" in _text("lightbox-view.js")
