"""Source text: the timing and layout this pins are measured in a browser (the 4x CPU numbers are on the row), and pytest has none, so these pin the script that gives them.

L-general-517: the lag reporter's floors are the lag budget's, its idle beat is slow, and
`apiJson` does not take a stack a request."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAG = (ROOT / "frontend/js/lag-watch.js").read_text()
BUDGET = (ROOT / "scratchpad/ui-sweeps/lagbudget.js").read_text()


def _num(src, pat):
    return int(re.search(pat, src).group(1))


def test_reporter_floors_match_the_budget():
    assert _num(LAG, r"const LAG_INPUT_MS = (\d+);") == _num(BUDGET, r"INPUT_MS \|\| (\d+)")
    assert _num(LAG, r"const LAG_BLOCK_MS = (\d+);") == _num(BUDGET, r"FRAME_MS \|\| (\d+)")
    assert "blockingDuration >= LAG_BLOCK_MS" in LAG


def test_idle_beat_is_not_ten_a_second():
    assert _num(LAG, r"LAG_IDLE\.beatMs = (\d+);") >= 250


def test_api_owner_is_cached_per_path():
    body = LAG[LAG.index("function lagApi(path)"):LAG.index("function lagApiWho")]
    assert "LAG_API_WHO.get(" in body and "new Error()" in body
    assert body.index("LAG_API_WHO.get(") < body.index("new Error()")
