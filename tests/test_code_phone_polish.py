"""Source text: the behaviour is in the browser and was measured there; this pins the wiring. L-documents-1555: the phone code bar's keys are one style, and the footer names the file type once."""

import re
from pathlib import Path

INDEX = Path("frontend/index.html").read_text()
STATUS = Path("frontend/js/documents-scroll-status.js").read_text()


def test_every_code_key_is_ghost_like_tab_and_undo() -> None:
    keys = re.findall(r'<button[^>]*class="(doc-code-key[^"]*)"', INDEX)
    assert len(keys) >= 16
    assert all("ghost" in k or "icon-only" in k for k in keys), keys


def test_the_counts_do_not_repeat_the_file_type_button() -> None:
    assert 'window.docTypeState?.opener?.isConnected ? "" : docFileType().label' in STATUS
