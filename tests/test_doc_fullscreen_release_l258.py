"""L-documents-258: leaving the Documents tab gives back the full screen the editor took (measured in the app:
fullscreenElement true and owned, tab hidden, then false and not owned)."""
from pathlib import Path

SRC = Path("frontend/js/documents-focus.js").read_text(encoding="utf-8")


def test_one_release_path_serves_leaving_the_mode_and_hiding_the_tab():
    assert "function docFocusReleaseFullscreen()" in SRC
    assert SRC.count("docFocusReleaseFullscreen()") >= 3
    assert 'new MutationObserver(() => {\n      if ($("tab-documents").classList.contains("hidden")) docFocusReleaseFullscreen();' in SRC
