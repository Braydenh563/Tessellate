"""Blind-test fixes on the finished builder (DOCUMENTS_PLAN 22.4 R11): picture click modifiers, the drag hint, help."""

from __future__ import annotations

from pathlib import Path
from tests._app_js import index_html_text
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
BUILDER = (JS / "diagram-builder.js").read_text(encoding="utf-8")
MULTI = (JS / "diagram-multi.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
INDEX = index_html_text()


def test_modified_click_on_the_picture_adds_to_the_pick():
    # 1740: Shift+click on the picture toggles like Ctrl (the whiteboard's way); the list keeps Shift for a range.
    assert "S.pickAt = (key) => toggle(key)" in MULTI
    assert "S.pickAt(key)" in BUILDER


def test_drag_hint_says_the_picture_lays_itself_out():
    # The line moved to diagram-steps.js `next` (dgbt-1109 3: a touch variant, and room under the builder's gzip cap); same words.
    assert "the picture lays itself out" in (JS / "diagram-steps.js").read_text(encoding="utf-8")


def test_chosen_row_does_not_spend_its_width_on_connect_words():
    assert '.dgm-block[aria-selected="true"] > .dgm-card .dgm-connect .ph-text' not in CSS


def test_the_guide_names_the_diagram_file_and_how_to_embed_one():
    assert "a .mmd diagram opens the builder" in guide("documents-toolbar")
    assert "![[name]]" in guide("diagram-elsewhere") and "exclamation mark" in guide()


def test_the_walkthrough_names_the_first_block_and_stays_with_ticks_until_the_first_arrow():
    """INBOX 1679: step 1 added a block called Step with nothing typing and hid the list at once. Now step 1 opens the name, the list
    stays (a tick on each step done) until an arrow exists, and step 3 arms the picked block's handle on the picture."""
    steps = (JS / "diagram-steps.js").read_text(encoding="utf-8")
    assert 'use.add(S, { shape: "rect", edit: true })' in steps
    assert "m.edges.length > 0" in steps and "dgm-done" in steps and "S.arm(" in steps
    assert "diagramModel.steps.sync(S, layout.length)" in BUILDER
    assert 'S.empty.classList.toggle("hidden", Boolean(layout.length))' not in BUILDER
    assert "S.arm = (from) => arm(from," in (JS / "diagram-edges.js").read_text(encoding="utf-8")
    assert ".dgm-empty.dgm-started .dgm-example" in CSS
    # Intent kept (the list says how to rename before there is an arrow); the words moved to diagram-steps.js `next` with a touch
    # variant (dgbt-1109 3), which also took 80 bytes out of the builder's gzip cap.
    assert "diagramModel.steps.next(S)" in BUILDER
    assert '["Double-click", ", or press Enter,"]' in steps and "a name${how} to rename it." in steps


def test_a_decisions_arrow_is_asked_in_one_dialog_with_yes_and_no_and_on_the_picture_with_the_offer_filled():
    joins = (JS / "diagram-joins.js").read_text(encoding="utf-8")
    edges = (JS / "diagram-edges.js").read_text(encoding="utf-8")
    assert 'segment: { label: "Quick answer"' in joins and "b.dataset.value" in joins and "branchWord" in joins
    assert "h.ops.branchWord(S.m, edge)" in edges and "offer !== edge.label" in edges
