"""Source text: a measured line length needs a browser; this pins the one 72ch measure (a new token would raise the token cap) and the prose it caps (L-ui-modernisation-606)."""
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")


def test_the_measure_caps_block_prose():
    rule = CSS[CSS.index("p.muted,\np.status,") :].split("}", 1)[0]
    for sel in (".empty-line", "#library-empty-text", ".extras-caveat", ".library-overview-note", ".reminder-hint"):
        assert sel in rule
    assert "max-inline-size: 72ch;" in rule
