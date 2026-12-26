"""Source text: the hang is a CSS fact (a negative indent and its padding) and the notice is built in extra-notice.js; pytest has no layout engine.

Settings, Models alignment (L-ui-modernisation-35, owner 2026-12-05).

Reads source text because the hang is a CSS fact (a negative indent and its padding);
the numbers are in the CHANGELOG line. Measured at 1440 and 390
(`scratchpad/ui-sweeps/settings-status-hang.js`): the model status line's dot is at
the box edge and every wrapped line starts 13.2px in, after it.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from tests._css_paths import css08_text  # noqa: E402  08-consistency.css was dissolved (UI plan 13b)

CSS = css08_text()
NOTICE_JS = (ROOT / "frontend" / "js" / "extra-notice.js").read_text(encoding="utf-8")


def test_status_dot_hangs_so_wrapped_words_start_after_it():
    start = CSS.index("#settings-modal .status:is(.ok, .off, .is-checking) {")
    body = CSS[start : CSS.index("}", start)]
    assert "padding-inline-start: calc(0.5em + var(--space-2))" in body
    assert "text-indent: calc(-0.5em - var(--space-2))" in body


def test_package_notice_button_is_sentence_case():
    assert '"Open packages"' in NOTICE_JS and "Open Packages" not in NOTICE_JS
