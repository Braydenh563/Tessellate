"""Source text: what is drawn needs a browser (the sweeps); held here is which code each report comes back to.

The position menu in a panel's head (owner, 2026-12-23: its rows were drawn over the Appearance panel, with no ground).

An open menu stands in `body`, not in its wrap, so "the wrap's last child" read after the press was the button, and the
next press wrote the menu's rows into it.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

EDGES = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "panel-edges.js").read_text(encoding="utf-8")

PAGE = """
const node = (name) => ({ name, kids: [], classList: { add() {}, remove() {} },
  get firstElementChild() { return this.kids[0]; }, get lastElementChild() { return this.kids.at(-1); },
  contains(x) { return x === this; }, replaceChildren(...k) { this.kids = k; }, querySelector: () => null });
const wrap = node("wrap"), opener = node("opener"), body = node("body");
wrap.kids = [opener]; wrap.addEventListener = (kind, run) => { wrap.pressed = run; };
const kebabMenu = () => wrap;
kebabMenu.rows = (menu, rows) => { menu.kids = [...menu.kids, ...rows]; };
kebabMenu.fill = (w, rows) => {
  const menu = node("menu"); kebabMenu.rows(menu, rows); w.kids.push(menu);
  w.press = () => { w.kids = w.kids.filter((k) => k !== menu); body.kids.push(menu); };
  return w;
};
const setLabel = () => {}, panelPlaceFlip = () => {}, panelPlaceRows = () => ["left", "right"], panelAdopt = {};
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_second_press_refills_the_menu_not_its_button():
    built = re.search(r"  panelAdopt\.placeMenu = .*?\n  };\n", EDGES, re.S).group(0)
    script = PAGE + built + """
      panelAdopt.placeMenu({});
      for (let i = 0; i < 3; i += 1) wrap.pressed({ target: opener, stopPropagation() {} });
      console.log(JSON.stringify([opener.kids, body.kids.map((m) => [m.name, m.kids])]));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-1500:]
    assert json.loads(out.stdout) == [[], [["menu", ["left", "right"]]]]
