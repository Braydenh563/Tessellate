"""Source text: the lock and unlock paths run in the browser, so the draft handoff (L-general-1119: an unsaved capture draft is not left in localStorage while locked) is read from the script."""

from tests._app_js import app_js_text


def test_lock_moves_the_draft_to_memory_and_unlock_restores_it() -> None:
    code = app_js_text()
    purge = code[code.index("function purgeLockedContent() {") :]
    purge = purge[: purge.index("\n}\n")]
    assert 'prefs.remove("captureDraft");' in purge and "draftBox.held = draftBox.value.trim() && draftBox.value" in purge
    start = code[code.index("function startApp() {") :][:500]
    assert "draftBox.value = draftBox.held;" in start and "draftBox.held = \"\";" in start


def test_read_queries_are_clipped_to_the_route_limit_l_general_1123() -> None:
    from pathlib import Path

    from tessellate.api.routes_read import MAX_CHARS

    root = Path(__file__).resolve().parents[1] / "frontend" / "js"
    assert f"slice(0, {MAX_CHARS})" in (root / "quickadd.js").read_text()
    assert f"slice(0, {MAX_CHARS})" in (root / "app-palette.js").read_text()
