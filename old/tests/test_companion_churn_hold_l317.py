"""Source text: no unit harness runs the page's closures; the measured run is the 10 documents and 20 view
switches in 15 s probe (CHANGELOG has its numbers).

L-ui-modernisation-317: flicking documents and editor views re-perched the in-app companion for each view's
toolbar ("its perch went", "covering a control"). Those two reasons now wait out a settle and a gap."""

import json
import subprocess

from tests._app_js import frontend_text

PLACE = frontend_text("avatars-place.js")


def _fn(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start) + 3]


def test_the_hold_and_the_gap_are_the_owners_numbers():
    assert "const NMB_COVER_HOLD_MS = 600;" in PLACE
    assert "const NMB_MOVE_GAP_MS = 3000;" in PLACE


def test_the_gate_waits_for_the_longer_of_the_settle_and_the_gap_then_looks_again():
    body = _fn(PLACE, "nmbChurnGate")
    assert "NMB_COVER_HOLD_MS - (now - c[kind])" in body and "NMB_MOVE_GAP_MS * 2 ** Math.min(c.tries, 5) - (now - c.last)" in body
    assert "setTimeout(queueNameMarkBuddyCheck, wait + 30)" in body
    assert "return false;" in body and "return true;" in body


def test_both_layout_reasons_go_through_the_gate_before_they_count_as_a_move():
    check = _fn(PLACE, "nameMarkBuddyCheck")
    perch = check.index('nmbChurnGate("perch", tab)')
    assert perch < check.index('nmb.moveWhy = "its perch went"')
    cover = check.index('nmbChurnGate("cover", tab)')
    assert cover < check.index('nmb.moveWhy = "covering a control"')


def test_a_clear_look_forgets_the_wait_so_a_switch_that_settles_never_moves_it():
    check = _fn(PLACE, "nameMarkBuddyCheck")
    assert 'nmbChurnClear("perch")' in check and 'nmbChurnClear("cover")' in check


def _gate_run(script: str) -> list:
    """The gate itself in Node, on a clock the script moves."""
    start = PLACE.index("const NMB_COVER_HOLD_MS")
    body = PLACE[start : PLACE.index("function nameMarkBuddyStillGood")]
    harness = (
        "let t = 0; const performance = { now: () => t }; const innerWidth = 1152, innerHeight = 676;"
        "const nmb = { grewAt: 0, perch: 'bar', x: 1, y: 2 }, nmbFollow = { scrollAt: 0 };"
        "const setTimeout = () => 1, clearTimeout = () => {}, queueNameMarkBuddyCheck = () => {};"
        + body
        + "const out = []; const run = (ms, tab = 'library') => { let n = 0;"
        "for (const end = t + ms; t < end; t += 500) if (nmbChurnGate('cover', tab)) n += 1; out.push(n); };"
        + script
        + "console.log(JSON.stringify(out));"
    )
    done = subprocess.run(["node", "-e", harness], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(done.stdout)


def test_a_page_with_no_clear_place_is_searched_less_and_less():
    """The owner's log, 2026-12-22: forty searches of 205 to 328 ms in two minutes, one every three seconds."""
    first, later = _gate_run("run(120000); run(600000);")
    assert first <= 6 and later <= 8


def test_a_scroll_new_content_or_another_tab_searches_at_the_short_gap_again():
    counts = _gate_run(
        "run(120000); t += 4000; nmbFollow.scrollAt = t - 1; run(5000);"
        "run(120000); t += 4000; nmb.grewAt = t - 1; run(5000);"
        "run(120000); t += 4000; run(5000, 'graph');"
    )
    assert counts[1] >= 1 and counts[3] >= 1 and counts[5] >= 1
