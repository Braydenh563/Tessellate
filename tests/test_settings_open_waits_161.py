"""Source text: the awaited fetch order is only visible in settings.js itself, a synchronous XHR leaves no trace at run time. L-general-161: Settings' body is awaited before the build, never read with a synchronous XHR."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings.js"


def test_open_awaits_the_fetch_before_building():
    """Open awaits the fetch before building: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = JS.read_text()
    start = text.index("async function openSettingsModal(")
    body = text[start : start + 2500]
    wait = body.index('await SURFACES.load("settings")')
    build = body.index('surfaceBuild("settings")')
    assert wait < build, "surfaceBuild ran first, so the body was read with a blocking request"
