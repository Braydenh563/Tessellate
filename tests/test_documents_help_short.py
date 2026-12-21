"""Source text: the behaviour is in the browser and was measured there; this pins the wiring. L-documents-1546 and L-documents-1553: the Documents help is one line per section with the rest folded, and it
leads with what the open file has (it is moved to <body> while open, so it carries the file kind itself)."""

import re
from pathlib import Path

from tests._app_js import index_html_text

INDEX = index_html_text()
CSS = Path("frontend/css/library-lazy.css").read_text()
KIND = Path("frontend/js/documents-file-kind.js").read_text()


def _popover() -> str:
    return re.search(r'<div class="help-body hidden" id="doc-dock-help".*?\n\s*</div>', INDEX, re.S).group(0)


def test_each_long_section_is_one_visible_line_with_the_rest_folded() -> None:
    body = _popover()
    for cls in ("doc-help-view", "doc-help-code", "doc-help-find", "doc-help-menu"):
        sec = re.search(rf'<div class="doc-help-sec {cls}"><p>(.*?)</p><details class="doc-help-more">', body, re.S)
        assert sec, cls
        assert len(sec.group(1)) <= 175, (cls, len(sec.group(1)))
    assert "Data files, diagrams and Vim keys" in body


def test_the_help_carries_the_file_kind_and_hides_the_other_kinds_sections() -> None:
    assert '$("doc-dock-help").classList.toggle("doc-is-code", code);' in KIND
    assert "#doc-dock-help.doc-is-code .doc-help-view" in CSS
    assert "#doc-dock-help:not(.doc-is-code) .doc-help-code" in CSS
    assert "#doc-dock-help.doc-is-code .doc-hint-prose" in CSS


def test_the_edit_read_segment_takes_presses_out_to_the_28px_dock() -> None:
    """L-documents-1547: the buttons are 24 tall inside the 28px well; a transparent overlay is the rest of the hit area."""
    forms = Path("frontend/css/01-forms-settings.css").read_text()
    assert "#doc-view-seg > button,\n" in forms and "#doc-view-seg > button::after," in forms


def test_help_names_f1_as_the_command_list_with_keys() -> None:
    """L-documents-1553: F1 already opens the editor's command list (documents-ide.js); the code help line now says so."""
    assert "F1 opens the command list, each with its key." in _popover()
    assert 'keys: "F1", run: () => docIdeOpenPalette()' in Path("frontend/js/documents-ide.js").read_text()
