"""Source text: the code editor's a11y rules from the L-documents-1907 audit (2044 to 2050), pinned where they live.
Measured numbers are in the LEDGER close notes (1440 and 390, both themes); no layout engine runs in pytest."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "frontend"


def _read(rel: str) -> str:
    return (FRONT / rel).read_text(encoding="utf-8")


def _strip(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def test_2044_code_selection_tint_is_stronger_than_accent_soft():
    css = _strip(_read("css/09-editor.css"))
    m = re.search(r"\.doc-content-code \.cm-content ::selection\s*\{([^}]*)\}", css)
    assert m, "no code selection rule"
    pct = int(re.search(r"var\(--accent\) (\d+)%", m.group(1)).group(1))
    assert pct >= 30  # 34 measured 1.68:1 light, 1.93:1 dark against the ground; accent-soft was 1.1


def test_2045_code_editor_shows_its_focus():
    """Intent moved (the design pass, 2026-12-22): a code file shows its focus with the same edge as prose, the
    dock's line in the accent; the four-sided outline began after the gutter and read as a stray box."""
    css = _strip(_read("css/09-editor.css"))
    m = re.search(r"\.doc-dock:has\(~ \.doc-panes \.doc-editor:focus-within\)\s*\{([^}]*)\}", css)
    assert m and "border-bottom-color: var(--accent)" in m.group(1)


def test_2046_selection_bar_goes_under_the_last_selected_line_when_it_cannot_go_above():
    js = _read("js/editor-selection-bar.js")
    assert "coordsAt(textarea.selectionEnd)" in js


def test_2047_fold_lane_is_the_target_floor_and_named():
    theme = _read("js/documents-cm-theme.js")
    assert '".cm-foldGutter": { width: "var(--target-min)" }' in theme
    view = _read("js/documents-view.js")
    assert 'icon.setAttribute("aria-label", open ? "Fold" : "Unfold")' in view
    assert "width: 1.5rem" in _read("css/library-lazy.css")


def test_2049_a_title_with_an_extension_names_the_new_documents_type():
    js = _read("js/documents-templates.js")
    assert "named?.ext" in js and "endsWith(`.${t.ext}`)" in js


def test_2050_vs_code_fold_chords_are_bound_in_every_editor():
    assert "foldKeymap" in _read("js/documents-view.js")  # Ctrl+Shift+[ and ] (measured: folds, text unchanged)


def test_2051_code_gutter_is_opaque_and_ctrl_h_in_find_opens_replace():
    css = _strip(_read("css/09-editor.css"))
    m = re.search(r"\.doc-content-code \.cm-gutters\s*\{([^}]*)\}", css)
    assert m and "background-color: var(--card)" in m.group(1)
    assert 'event.key.toLowerCase() === "h"' in _read("js/documents-find-panel.js")


def test_2048_phone_key_strip_fades_while_more_keys_lie_past_the_edge():
    css = _strip(_read("css/library-lazy.css"))
    assert "@keyframes doc-bar-fade" in _read("css/07-whiteboard-misc.css") and "animation-timeline: scroll(self inline)" in css


def test_2032_status_bar_shortcut_titles_are_short_names():
    """The ratchet in test_ui_recipes misses `shortcutTitle("...")` and template literals; the status bar's own are held here."""
    js = _read("js/status-bar.js")
    for lit in re.findall(r'shortcutTitle\(\s*[`"]([^`"]+)[`"]', js):
        assert len(lit.replace("${guideName}", "Atlas")) <= 40, lit
    assert "Click to open Activity, where" not in js


def test_2052_import_report_sheet_opens_before_the_report_arrives():
    js = _read("js/app-import.js")
    body = js[js.index("async function openImportReport"):]
    assert body.index("openSheet(") < body.index("await apiJson") and "Loading the report" in body
