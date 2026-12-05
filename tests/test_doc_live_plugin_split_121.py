"""Source text: the rule is about how documents-cm.js is cut into functions, which is a property of the source, not of its behaviour.

L-documents-121: `docLivePlugin` is the plugin class only; the build, the patch and the click handler are their own functions.
"""

import re
from pathlib import Path

CM = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-cm.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    start = re.search(rf"^  (?:function {name}\b|const {name} =)", CM, re.M).start()
    end = re.search(r"^  (?:\}|\};)$", CM[start:], re.M).end()
    return CM[start : start + end]


def test_the_plugin_is_composed_from_named_pieces():
    plugin = _body("docLivePlugin")
    assert len(plugin.splitlines()) < 150
    for call in ("docLiveBuild(d, view, this.record)", "docLivePatchRegion(syntaxTree, update, this.visible)", "mousedown: docLiveMousedown"):
        assert call in plugin
    assert "function build(" not in plugin and "function patchRegion(" not in plugin


def test_each_piece_is_a_top_level_function_of_the_closure():
    for name in ("docLiveBuild", "docLivePatchRegion", "docLivePatchLeaf", "docLiveMousedown", "docLiveVisibleOf"):
        assert re.search(rf"^  (?:function {name}\b|const {name} =)", CM, re.M), name
    assert "docLivePluginCache = ViewPlugin.fromClass(" in CM
