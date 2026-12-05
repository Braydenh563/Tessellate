"""The note formatting bar keeps one control order, folded or open (L-ui-modernisation-34).

Reads source text because the order is a CSS fact: folded, the tools cluster was
one flex item with the mode switch pushed after it, so the fold chevron sat left
of the switch. Measured at 1440 and 390: the chevron's right edge is the same
folded and open (1390.4 and 332.4), the switch before the outline button before
the chevron in both.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
HAS = r":has\(> :is\(#entry-view-seg, #entry-preview-toggle, \[data-note-preview\]\)\)"


def _body(selector_tail: str) -> str:
    match = re.search(r"\.doc-toolbar\.is-collapsed" + HAS + re.escape(selector_tail) + r"\s*\{([^}]*)\}", CSS)
    assert match, f"no folded-bar rule for {selector_tail}"
    return match.group(1)


def test_folded_bar_lays_the_cluster_out_with_the_switch():
    assert "display: contents" in _body(" > .doc-toolbar-tools")


def test_folded_order_is_word_then_switch_then_cluster_controls():
    word = int(re.search(r"\.doc-toolbar\.is-collapsed > \.doc-toolbar-tools > \.doc-toolbar-collapsed-name \{\s*order:\s*(\d+)", CSS).group(1))
    # One selector per control (the list-:is() ratchet, tests/test_css_rule_buckets.py), the last one anchors the rule.
    named = r" > .doc-toolbar-tools > .doc-toolbar-collapse"
    controls = [".doc-toolbar-more", ".doc-toolbar-layout", ".doc-toolbar-gutter", ".doc-toolbar-collapse"]
    for control in controls:
        assert re.search(HAS + re.escape(" > .doc-toolbar-tools > " + control) + r"\s*[,{]", CSS), control
    rest = int(re.search(r"order:\s*(\d+)", _body(named)).group(1))
    switch = int(re.search(r"\.doc-toolbar\.is-collapsed > #entry-view-seg \{\s*order:\s*(\d+)", CSS).group(1))
    assert word < switch < rest, "folded: word, then the mode switch, then the cluster (outline, chevron last)"
