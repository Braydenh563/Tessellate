"""A theme change fades the old canvas frame out over the new one (L-graph-28): copied before the tokens change, skipped under reduced motion."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import raw_with_pieces

SCRIPT = r"""
const src = process.argv[1];
const run = new Function(`
  let still = false;
  const GC = { gcStill: () => still };
  const uiTiming = () => ({ duration: 0, easing: 'ease-out' });  // the motion scale's reader (ac796631), which the ghost's fade asks for its easing
  const made = [], anims = [];
  const document = { createElement: () => ({ style: {}, attrs: {}, getContext: () => ({ drawImage: () => made.push("copy") }), setAttribute(k, v) { this.attrs[k] = v; }, remove() {}, animate(frames, o) { const a = {}; anims.push([frames, o, a]); return a; } }) };
  ${src}
  const canvas = { width: 800, offsetWidth: 400, offsetHeight: 300, offsetLeft: 0, offsetTop: 0, after: () => made.push("placed") };
  const s = { canvas };
  gcThemeGhost(s, 160);
  const out = { made: made.slice(), ms: anims[0][1].duration, from: anims[0][0][0].opacity, to: anims[0][0][1].opacity, hidden: s.themeGhost.attrs["aria-hidden"] };
  anims[0][2].onfinish(); out.cleared = s.themeGhost === null;
  made.length = 0; still = true; gcThemeGhost(s, 160); out.still = made.length;
  still = false; gcThemeGhost(s, 0); out.zero = made.length;
  return out;
`);
console.log(JSON.stringify(run()));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_old_frame_is_copied_and_faded_unless_motion_is_reduced() -> None:
    sel = raw_with_pieces("graph-canvas-select.js")
    body = sel[sel.index("function gcThemeGhost(") : sel.index("Object.assign(GC, {", sel.index("function gcThemeGhost("))]
    out = json.loads(subprocess.run(["node", "-e", SCRIPT, body], capture_output=True, text=True, check=True).stdout)
    assert out["made"] == ["copy", "placed"] and out["ms"] == 160 and out["from"] == 1 and out["to"] == 0
    assert out["hidden"] == "true" and out["cleared"] is True
    assert out["still"] == 0 and out["zero"] == 0


def test_the_ghost_is_taken_after_the_new_tokens_are_read_and_before_the_caches_clear() -> None:
    canvas = raw_with_pieces("graph-canvas.js")
    block = canvas[canvas.index("function gcThemeChanged(") :]
    block = block[: block.index("\n  }\n")]
    assert block.index("gcReadTokens(gcTab)") < block.index("GC.gcThemeGhost(") < block.index("gcSpriteCache.clear()")
