"""A dashboard widget never stays on "Loading…" (INBOX 513: Stats, Streak and
the constellation "stuck loading"). The three share one `/insights/stats`
request; one that never answered left all three empty, which the CSS shows as
"Loading…" for good. Measured by `scratchpad/ui-sweeps/dashstay.js`, second phase (a stats
request held open: both cards end on Retry; Retry draws them)."""
from pathlib import Path

from tests._app_js import script_file_text, with_pieces

_DIR = Path(__file__).resolve().parents[1] / "frontend" / "js"
#: The constellation is dash-art.js since INBOX 1530 (d).
JS = with_pieces("dashboard.js") + "\n" + (_DIR / "dash-art.js").read_text(encoding="utf-8")


def test_the_shared_stats_request_has_a_deadline_and_forgets_a_failure():
    js = JS
    assert 'apiJson("/insights/stats", { timeoutMs: 15000 })' in js
    assert "if (dashStatsInflight === pending) dashStatsInflight = null;" in js


def test_every_widget_mounts_through_the_stall_guard():
    js = JS
    assert "mountWidgetBody(widget, body);" in js
    assert "widget.render(body))\n        .catch" not in js
    assert '"This is taking longer than it should."' in js


def test_a_widget_that_draws_nothing_is_the_error_state_not_an_empty_card():
    """Source text: a lazy widget's stand-in resolves when its file could not be fetched, so the render looked
    finished and the card stayed empty (2026-12-22, `skyfail` sweep with dash-art's bundle refused)."""
    mount = JS[JS.index("function mountWidgetBody(widget, body) {") :]
    after = mount[mount.index(".then(() => widget.render(body))") :]
    assert after.index('throw new Error("nothing drawn")') < after.index("done();")
    assert after.index("done();") < after.index("failed(\"Couldn't load this widget.\")")


def test_the_constellation_waits_for_its_library():
    #: Its library is dash-art-still.js, in its own bundle and before it: no fetch of its own to stall on.
    entries = script_file_text("lazy-entries.js")
    bundle = entries[entries.index("dashArt: [") :].split("]", 1)[0]
    assert bundle.index("dash-art-still.js") < bundle.index('"/js/dash-art.js"')
