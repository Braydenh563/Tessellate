"""Source text: mermaid-said.js is read from the file; the description
(labels, aria-describedby) was measured in the rendered page."""
import pathlib

JS = pathlib.Path(__file__).resolve().parents[1] / "frontend/js"


def test_picture_is_described_by_its_labels():
    src = (JS / "mermaid-said.js").read_text()
    assert 'querySelectorAll("text, foreignObject")' in src
    assert 'img.setAttribute("aria-describedby", said.id)' in src
    assert "mermaidSaid(img, svg)" in (JS / "mermaid-draw.js").read_text()
    assert "/js/mermaid-said.js" in (JS / "lazy-entries.js").read_text()
