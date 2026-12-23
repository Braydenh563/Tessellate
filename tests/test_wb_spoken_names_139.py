"""L-whiteboard-139: what the Tab walk says for a picture, a connector and a Mermaid diagram.

A picture was "Picture" whatever its alt text, a connector "Connector" whatever it joined,
a diagram "Mermaid diagram" whatever its title (WCAG 1.1.1, 4.1.2). Run in node: the real
`wbItemSpokenName` over a stub board.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


def _fn(text: str, name: str) -> str:
    match = re.search(rf"^function {re.escape(name)}\(.*?^}}\n", text, re.MULTILINE | re.DOTALL)
    assert match, f"{name} is gone"
    return match.group(0)


def _say(items: str) -> list[str]:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    bar = frontend_text("whiteboard-bar.js")
    inter = frontend_text("whiteboard-interchange.js")
    clip = frontend_text("whiteboard-clipboard.js")
    shapes = re.search(r"^const WB_SHAPE_NAMES = \{.*?^\};\n", bar, re.MULTILINE | re.DOTALL)
    assert shapes
    script = (
        shapes.group(0)
        + _fn(frontend_text("whiteboard-clipboard.js"), "wbIsLinkSketch")
        + _fn(inter, "wbMermaidKind")
        + _fn(clip, "wbMermaidTitle")
        + _fn(clip, "wbLinkEndWords") + _fn(clip, "wbLinkSpokenName")
        + _fn(clip, "wbLinkData") + "wbLinkData.spokenName = wbLinkSpokenName;\n" + _fn(clip, "wbPictureWords") + _fn(clip, "wbDiagramWords") + _fn(clip, "wbCardWord")
        + _fn(bar, "wbCardSpokenName") + _fn(bar, "wbItemSpokenName")
        + "const WB_MAP_KINDS = new Set(['topic', 'note', 'document', 'file', 'link']); const wbMapLabel = (i) => i.data.label; const wbFrameTitle = (i) => i.data.title;\n"
        "const noteNamePlain = (t, n) => String(t || '').slice(0, n); const allEntries = [{ id: 7, content: 'Budget' }];\n"
        "const WB_MORE_SHAPES = { 'shape-cylinder': { label: 'Cylinder' } };\n"
        "const wbSketchParsedData = (s) => JSON.parse(s.data);\n"
        "const wbState = { nodes: [{ id: 1, entry_id: 7 }], objects: [\n"
        "  { id: 1, kind: 'text', data: { content: 'Idea' } }, { id: 2, kind: 'text', data: { content: 'Plan' } },\n"
        "  { id: 3, kind: 'image', data: { url: '/m/a.png' } }], sketches: [{ id: 5, data: '{\"type\": \"link-arrow\"}' }, { id: 6, data: '{\"shape\":\"rect\"}' }] };\n"
        "const wbLinkItem = (kind, id) => (kind === 'object' ? wbState.objects : kind === 'sketch' ? wbState.sketches : wbState.nodes).find((i) => i.id === id) || null;\n"
        f"console.log(JSON.stringify({items}.map(([k, i]) => wbItemSpokenName(k, i))));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    return json.loads(out)


def _link(**data: object) -> str:
    return json.dumps(["sketch", {"data": json.dumps({"type": "link-arrow", **data})}])


def test_a_picture_is_named_by_its_alt_text_then_its_file_name() -> None:
    said = _say(
        "[['object', { kind: 'image', data: { alt: 'Floor plan', name: 'IMG_1.png' } }],"
        " ['object', { kind: 'image', data: { name: 'IMG_1.png' } }], ['object', { kind: 'image', data: {} }]]"
    )
    assert said == ["Picture: Floor plan", "Picture: IMG_1.png", "Picture"]


def test_a_connector_names_both_of_its_ends() -> None:
    said = _say(
        "["
        + ", ".join(
            [
                _link(sourceId=1, sourceKind="object", targetId=2, targetKind="object"),
                _link(sourceId=1, sourceKind="object", targetId=2, targetKind="object", label="blocks"),
                _link(sourceId=1, targetId=3, targetKind="object"),
                _link(sourceId=6, sourceKind="sketch"),
                _link(targetId=2, targetKind="object"),
                _link(sourceId=5, sourceKind="sketch", targetId=99, targetKind="object"),
                _link(),
            ]
        )
        + "]"
    )
    assert said == [
        "Connector from Idea to Plan",
        "Connector from Idea to Plan: blocks",
        "Connector from Budget to Picture",
        "Connector from Rectangle",
        "Connector to Plan",
        "Connector from Connector",
        "Connector",
    ]


def test_a_mermaid_diagram_is_named_by_its_kind_and_title() -> None:
    sources = [
        "flowchart LR\n  accTitle: Sign-up flow\n  a --> b",
        "---\ntitle: Release plan\n---\ngantt\n  section A",
        "pie title Pets\n  \"Dogs\": 3",
        "flowchart LR\n  title --> b",
        "sequenceDiagram\n  A->>B: hi",
    ]
    said = _say(json.dumps([["object", {"kind": "diagram", "data": {"mermaid": s}}] for s in sources]))
    assert said == [
        "Mermaid flowchart diagram: Sign-up flow",
        "Mermaid diagram: Release plan",
        "Mermaid diagram: Pets",
        "Mermaid flowchart diagram",
        "Mermaid sequence diagram",
    ]


def test_a_card_that_points_at_something_is_named_for_it() -> None:
    """A file card was read out, and listed in Layers, as "Topic: shot-list.csv"."""
    kinds = ["note", "document", "file", "link", "topic"]
    said = _say(json.dumps([["object", {"kind": k, "data": {"label": "Plan"}}] for k in kinds]))
    assert said == ["Linked note: Plan", "Document: Plan", "File: Plan", "Link: Plan", "Topic: Plan"]


def test_the_drawn_diagram_carries_the_same_name() -> None:
    """One name: the Tab walk's announcement and the element's own `aria-label` cannot drift."""
    body = _fn(frontend_text("whiteboard-interchange.js"), "wbPaintDiagram")
    assert 'node.setAttribute("aria-label", wbItemSpokenName("object", d))' in body


def test_a_shape_from_the_library_is_said_by_its_name() -> None:
    """A cylinder read "Drawing" in Layers beside every other shape (the 2026-12-22 audit)."""
    items = json.dumps([
        ["sketch", {"data": json.dumps({"shape": "shape-cylinder"})}],
        ["sketch", {"data": json.dumps({"shape": "custom", "shapeName": "Cloud"})}],
        ["sketch", {"data": json.dumps({"shape": "custom"})}],
    ])
    assert _say(items) == ["Cylinder", "Cloud", "Shape"]
