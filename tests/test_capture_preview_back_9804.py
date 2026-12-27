"""The earlier note's preview over Capture (L-ui-modernisation-9804, 9806): Back closes it first, its matched words wrap."""

import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _closer():
    source = (JS_DIR / "router-overlays.js").read_text(encoding="utf-8")
    start = source.index("function routerCloseTopOverlay")
    return source[start : source.index("\n}\n", start) + 3]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(("pinned", "spent"), [("true", "true true"), ("false", "false false")])
def test_back_closes_a_preview_first(pinned, spent):
    script = (
        f"let restored;const citationPeekState={{panel:{{}},pinned:{pinned}}};"
        "const closeCitationPeek=(o)=>{restored=o.restoreFocus;citationPeekState.panel=null;};"
        "const document={querySelector:()=>null,getElementById:()=>null,querySelectorAll:()=>[]};"
        + _closer()
        + "console.log(routerCloseTopOverlay(), restored, citationPeekState.panel);"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    assert out == f"{spent} null"


def test_the_matched_words_wrap():
    css = (JS_DIR.parent / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    rule = css[css.index(".citation-peek-terms {") :]
    assert "white-space: normal" in rule[: rule.index("}")]
