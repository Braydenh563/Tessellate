"""Source text: no unit harness runs the page's closures; the measured run is the 10 documents and 20 view
switches in 15 s probe (CHANGELOG has its numbers).

L-ui-modernisation-317: flicking documents and editor views re-perched the in-app companion for each view's
toolbar ("its perch went", "covering a control"). Those two reasons now wait out a settle and a gap."""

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
    assert "NMB_COVER_HOLD_MS - (now - c[kind])" in body and "NMB_MOVE_GAP_MS - (now - c.last)" in body
    assert "setTimeout(queueNameMarkBuddyCheck, wait + 30)" in body
    assert "return false;" in body and "return true;" in body


def test_both_layout_reasons_go_through_the_gate_before_they_count_as_a_move():
    check = _fn(PLACE, "nameMarkBuddyCheck")
    perch = check.index('nmbChurnGate("perch")')
    assert perch < check.index('nmb.moveWhy = "its perch went"')
    cover = check.index('nmbChurnGate("cover")')
    assert cover < check.index('nmb.moveWhy = "covering a control"')


def test_a_clear_look_forgets_the_wait_so_a_switch_that_settles_never_moves_it():
    check = _fn(PLACE, "nameMarkBuddyCheck")
    assert 'nmbChurnClear("perch")' in check and 'nmbChurnClear("cover")' in check
