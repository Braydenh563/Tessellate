"""Source text: the desk page is a webview script; its menu wiring is read from the file and topRemark is run in node.
L-general-1103 part 3: the desktop figure's click menu says the top remark, from the same `/insights/remarks`
the in-app click asks. The desk page is a webview script, so its rules are read from the source and the one
function is run on fake fetch results in node."""
import json
import subprocess
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")


def _fn():
    return "async function topRemark()" + JS.split("async function topRemark()")[1].split("\n  }\n")[0] + "\n  }\n"


def test_click_menu_asks_the_remarks_route_only_in_the_overlay_and_leads_with_it():
    """Source text: the menu is built inside the pywebview card, which no test here can drive; `topRemark` itself runs in node below."""
    assert 'call("/insights/remarks")' in JS
    assert "const remark = overlay ? await topRemark() : [];" in JS
    assert "groups(remark, capture, open, withFigure)" in JS
    assert 'nameMarkBuddyActOff("remark")' in JS  # the same switch as the in-app figure


def _run(reply, off=False, locked=False):
    script = f"""
let locked = {json.dumps(locked)}, refusal = "", menuKind = "menu";
const nameMarkBuddyActOff = () => {json.dumps(off)};
const note = (t) => ({{note: t}}); const item = (l) => ({{item: l}});
const leave = () => {{}}; const openMenu = () => {{}};
const call = async () => ({json.dumps(reply)} === null ? new Promise(() => {{}}) : {{ok: true, json: async () => ({json.dumps(reply)})}});
{_fn()}
topRemark().then((r) => console.log(JSON.stringify(r)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_top_remark_is_a_note_with_its_action():
    reply = {"remarks": [{"text": "A reminder is due."}, {"text": "later"}]}
    assert _run(reply) == [{"note": "A reminder is due."}]
    act = {"label": "Set a reminder", "text": "x", "due_at": "2026-01-01T00:00:00Z", "entry_id": 3}
    assert _run({"remarks": [{"text": "On this day.", "act": act}]}) == [{"note": "On this day."}, {"item": "Set a reminder"}]


def test_nothing_to_say_the_switch_off_locked_or_slow_leaves_the_menu_alone():
    assert _run({"remarks": []}) == []
    assert _run({"remarks": [{"text": "hi"}]}, off=True) == []
    assert _run({"remarks": [{"text": "hi"}]}, locked=True) == []
    assert _run(None) == []  # no answer in 1.2 s


def test_overlay_click_reaches_the_card_that_asks():
    """Source text: the click comes from the Windows overlay window, which needs the desktop and its hardware."""
    py = (Path(__file__).resolve().parents[1] / "src" / "tessellate" / "core" / "desk_companion.py").read_text(encoding="utf-8")
    assert "_overlay_click" in py and "overlay" in py
