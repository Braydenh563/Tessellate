"""Source text: the code editor audit rows fix classic browser scripts that share one global scope, so the guards are pinned by their words here and the behaviour is measured in Chromium by the sweeps named on each ledger row.

The code editor audit of 2026-12-06 (L-documents-147 to 169), one test per row.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.core import activity, jobruns

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_a_leased_run_whose_tab_went_away_leaves_the_running_list():
    """L-documents-147: `_prune` dropped the job but left its ledger run live,
    so /tasks listed the run as running for ever."""
    activity.clear()
    job = activity.start("code-run", "Running page.html", stoppable=True, lease=12.0)
    assert jobruns.live_kinds() == {"code-run"}
    job.beat -= 13.0
    assert activity.snapshot() == []
    assert jobruns.live_kinds() == set()
    assert job.run.ended
    activity.clear()


def test_menu_typeahead_ignores_keys_typed_in_a_text_field():
    """L-documents-148: a letter typed in a menu's filter field moved focus to a row."""
    menus = frontend_text("menus.js")
    helper = menus[menus.index("wireMenuKeyboard.typeahead = ") :][:900]
    assert 'event.target.closest?.("input, textarea")' in helper


def test_the_run_prelude_removes_the_webrtc_constructors():
    """L-documents-151: the sandbox's no-network held for HTTP only; ICE sent STUN packets out."""
    from tessellate.api import run_sandbox

    prelude_line = next(ln for ln in run_sandbox.RUN_SANDBOX_HTML.splitlines() if "'RTCPeerConnection'" in ln)
    assert "'webkitRTCPeerConnection'" in prelude_line and "value:undefined" in prelude_line
