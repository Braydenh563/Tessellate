"""Source text: full screen is a browser or window state that needs a real window (measured in the app: fullscreenElement
true and owned, tab hidden, then false and not owned), so this pins who calls the one release path. L-documents-258."""
from pathlib import Path


def test_one_release_path_serves_leaving_the_mode_and_leaving_the_tab():
    view = Path("frontend/js/documents-view-size.js").read_text(encoding="utf-8")
    focus = Path("frontend/js/documents-focus.js").read_text(encoding="utf-8")
    tabs = Path("frontend/js/navigation-tabs.js").read_text(encoding="utf-8")
    assert "function docFocusReleaseFullscreen()" in view
    assert "docViewSize.release();" in focus
    assert 'from === "documents" && name !== "documents") window.docViewSize?.release()' in tabs
