"""Source text: lifts `wbItemBBox.edgeAnchor` out of the groups file into node with stub helpers; the drop itself needs a browser, measured in the sweep below.

L-whiteboard-152: a connector end dropped near an item's border, away from the 8 fixed points, sits at that point.

Measured 2026-12-20, 200x100 sticky at (400,300): a drop at (466,301) anchors {x:0.33,y:0}, (601,325) anchors {x:1,y:0.25},
(500,300) still the fixed {x:0.5,y:0}, and (500,350) inside or (500,280) outside stays null (a floating end).
"""

import json
import re
import subprocess
from pathlib import Path

JSD = Path(__file__).resolve().parent.parent / "frontend" / "js"
JS = (JSD / "whiteboard-connectors.js").read_text()
GROUPS = (JSD / "whiteboard-groups.js").read_text()


def test_nearest_anchor_falls_back_to_an_edge_point():
    assert "return best || wbItemBBox.edgeAnchor(kind, item, px, py, thresholdPx);" in JS


def test_edge_anchor_values():
    fn = re.search(r"  wbItemBBox\.edgeAnchor = .*?\n  };\n", GROUPS, re.S).group(0)
    prog = (
        "const box={minX:400,minY:300,maxX:600,maxY:400};"
        "function wbItemBBox(){return box;} const wbBoxCenter=()=>({x:500,y:350}), wbItemRotation=()=>0, wbRotatePoint=(p)=>p, wbSketchFrame=()=>null; wbItemBBox.turned=(k,i)=>({box,rot:0});"  # an unframed item (L-whiteboard-1576)
        + fn
        + "console.log(JSON.stringify([wbItemBBox.edgeAnchor('o',{},466,301,16),wbItemBBox.edgeAnchor('o',{},601,325,16),wbItemBBox.edgeAnchor('o',{},500,350,16),wbItemBBox.edgeAnchor('o',{},500,280,16)]));"
    )
    out = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout)
    assert out == [{"x": 0.33, "y": 0}, {"x": 1, "y": 0.25}, None, None]
