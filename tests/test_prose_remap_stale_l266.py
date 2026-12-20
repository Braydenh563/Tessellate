"""Source text: remap lives in a plugin that needs a CodeMirror view, so the
guard is read from the file; the crash and its absence were measured in the page."""
import pathlib

SRC = (pathlib.Path(__file__).resolve().parents[1] / "frontend/js/documents-prose-check.js").read_text()


def test_remap_drops_findings_made_for_another_text():
    body = SRC[SRC.index("    remap(changes) {"):]
    body = body[: body.index("changes.mapPos")]
    assert "finding.end > changes.length" in body
    assert "docProseFound = [];" in body
