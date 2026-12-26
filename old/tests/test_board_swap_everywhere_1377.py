"""Source text: the swap is cut out of its lazy board script and run in node, since pytest has no browser; the assertion is on what the run changes, not on the text.

Swap this emoji everywhere swaps (L-ui-modernisation-1377).

`wbStickerSwap` awaited `pickIconOrEmoji`, which resolves `{close, panel}` once the
panel is open: never the choice. `choice.value` was undefined, so Swap returned
at once and no copy changed. Run in node with the picker's real contract (open
resolves, the pick arrives through `onPick`).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import _js_scope

SRC = _js_scope.unwrapped(
    (Path(__file__).resolve().parents[1] / "frontend" / "js" / "whiteboard-map-stamps.js").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _swap(pick: dict) -> dict:
    fn = re.search(r"^async function wbStickerSwap\(\).*?^\}", SRC, re.S | re.M)
    assert fn, "wbStickerSwap must exist"
    script = f"""
const copies = [{{ kind: "item", item: {{ data: {{ content: "\\u{{1F600}}" }} }} }}, {{ kind: "item", item: {{ data: {{ content: "\\u{{1F600}}" }} }} }}];
const seen = {{}};
const document = {{ querySelector: () => null }};
const wbStickerCopies = () => copies;
const pickIconOrEmoji = (opts) => {{ seen.modes = opts.modes; setTimeout(() => opts.onPick({json.dumps(pick)}), 5); return Promise.resolve({{ close() {{}}, panel: {{}} }}); }};
const wbRecordGesture = async (fn) => fn();
const wbSaveMany = async (list) => {{ seen.saved = list.length; }};
const wbScheduleRender = () => {{}};
const wbAnnounce = (text) => {{ seen.said = text; }};
const nounCount = (n, a, b) => `${{n}} ${{n === 1 ? a : b}}`;
const toast = (text) => {{ seen.toast = text; }};
{fn.group(0)}
wbStickerSwap().then(() => console.log(JSON.stringify({{ ...seen, contents: copies.map((c) => c.item.data.content) }})));
"""
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_a_picked_emoji_replaces_every_copy() -> None:
    got = _swap({"kind": "emoji", "value": "\U0001f389", "name": "party popper"})
    assert got["contents"] == ["\U0001f389", "\U0001f389"]
    assert got["saved"] == 2 and got["said"] == "2 copies swapped."


def test_the_picker_opens_on_the_kind_being_swapped() -> None:
    assert _swap({"kind": "emoji", "value": "\U0001f389"})["modes"] == ["emoji"]
