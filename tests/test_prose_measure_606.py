"""Source text: a measured line length needs a browser; this pins the one 72ch measure (a new token would raise the token cap) and the prose it caps (L-ui-modernisation-606)."""
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(file: str, start: str) -> str:
    text = (CSS / file).read_text(encoding="utf-8")
    return text[text.index(start) :].split("}", 1)[0]


def test_the_measure_caps_block_prose():
    # The shell's own prose is in the boot sheet; the Settings and Library notes sit with their lazy sheets (boot budget).
    for file, start, selectors in (
        ("00-tokens-shell.css", "p.muted,\np.status {", ("p.status",)),
        ("settings-controls-lazy.css", ".log-dropped,\n.extras-caveat", (".extras-caveat",)),
        ("library-lazy.css", "#library-empty-text {", ("#library-empty-text",)),
        ("library-lazy.css", ".library-overview-note {", (".library-overview-note",)),
    ):
        rule = _rule(file, start)
        assert all(sel in rule for sel in selectors)
        assert "max-inline-size: 72ch;" in rule
