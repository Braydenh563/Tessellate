"""Code editor rows L-documents-164 to 175 (worker pass, 2026-12-06)."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _purge() -> str:
    return frontend_text("app.js").split("function purgeLockedContent()", 1)[1].split("\nasync function lockNow", 1)[0]


def test_lock_drops_the_debugger_breakpoints_key():
    # L-documents-174: lines and conditions are code; they leave with the lock.
    assert 'localStorage.removeItem("doc-debug-breakpoints")' in _purge()


def test_the_breakpoint_lane_meets_the_24_px_target():
    rules = frontend_text("documents-cm-theme-rules.js")
    lane = rules.split('".cm-debug-gutter .cm-gutterElement": {', 1)[1].split("},", 1)[0]
    assert 'width: "1.5rem"' in lane
