"""The status bar's Undo takes the step's own notice with it (L-ui-modernisation-9805): no "Linked" beside "Undone"."""

import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_steps_own_notices_go_before_it_runs_and_others_stay():
    source = (JS_DIR / "status.js").read_text(encoding="utf-8")
    start = source.index("function historyTurn(")
    script = (
        "const gone=[];const historyQueue={step:Promise.resolve()};"
        "const cards=[{toastUndo:true,toastText:'Linked.',n:'linked'},{toastText:'Saved.',n:'saved'}];"
        "const toastHost=()=>({children:cards}),dismissToast=(c)=>gone.push(c.n);"
        + source[start : source.index("\n}\n", start) + 3]
        + "historyTurn(()=>gone.join()).then((said)=>console.log(said));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    assert out == "linked"
