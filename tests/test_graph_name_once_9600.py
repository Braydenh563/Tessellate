"""L-general-9600: just after the Graph opens its names looked doubled. A name that changed side as the map settled was
drawn at the new side while a copy faded at the old: at 500 notes and 4x CPU, up to four names at once for 0.7 s.
`gcDrawLabels` runs here in node, on a pen that writes down each name and where."""

import json
import re
import subprocess

from tests._js_scope import canvas_text

CANVAS = canvas_text()


def _fn(name: str) -> str:
    return re.search(rf"^function {name}\(.*?^\}}", CANVAS, re.S | re.M).group(0)


def _frames(seats: list[dict], step: float) -> list[list]:
    script = "\n".join(
        [
            "let said = [];",
            "const plain = () => {}, gcDressName = () => plain, gcLabelPlates = () => true;",
            "const gcDrawPlates = (ctx, s, list) => list.map(({ node, spot, a }) => ({ text: spot.text, align: spot.align, x: node.x + spot.dx, y: node.y + spot.dy, a }));",
            "const gcTokens = { font: 'x', ink: '#000', card: '#fff' };",
            _fn("gcFadeToward"),
            _fn("gcNameSpot"),
            _fn("gcDrawLabels"),
            "const ctx = new Proxy({ x: 0, y: 0 }, { get: (o, key) => key === 'getTransform' ? () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 })",
            "  : key === 'setTransform' ? (...m) => { [o.x, o.y] = [m[4], m[5]]; } : key === 'fillText' ? (text) => said.push([text, o.x]) : () => {}, set: () => true });",
            "const node = { id: 1, x: 100, y: 100 }, s = { byId: new Map([[1, node]]), dims: { w: 900, h: 600 }, nodes: [node] };",
            f"const out = []; for (const seat of {json.dumps(seats)}) {{ said = [];",
            f"  gcDrawLabels(ctx, s, [{{ id: 1, y: 100, left: 0, right: 9, top: 0, bottom: 9, ...seat }}], {step}, 1); out.push(said); }}",
            "console.log(JSON.stringify(out));",
        ]
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


RIGHT, LEFT = {"text": "Boiler", "align": "left", "x": 110}, {"text": "Boiler", "align": "right", "x": 90}


def test_a_name_that_changes_side_is_never_on_both() -> None:
    drawn = _frames([RIGHT] * 5 + [LEFT] * 10, 0.25)
    assert all(len(names) <= 1 for names in drawn), drawn
    assert drawn[4] == [["Boiler", 110]] and drawn[-1] == [["Boiler", 90]]
    assert drawn[5] == [["Boiler", 110]], "it leaves where it stood, and only then shows at the new side"


def test_with_no_fade_it_is_at_the_new_side_at_once() -> None:
    assert _frames([RIGHT, LEFT], 1) == [[["Boiler", 110]], [["Boiler", 90]]]


def test_a_name_cut_to_another_length_changes_in_place() -> None:
    drawn = _frames([RIGHT] * 5 + [{**RIGHT, "text": "Boil..."}], 0.25)
    assert drawn[-1] == [["Boil...", 110]]
