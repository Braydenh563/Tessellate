"""Source text: L-documents-1342, every typed empty line keeps its height in Live, so the caret can move through them."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_a_run_of_blank_lines_is_not_collapsed_to_zero_height():
    assert "gap-extra" not in (JS / "documents-cm.js").read_text(encoding="utf-8").replace("//:", "")
    assert "gap-extra" not in (JS / "documents-cm-theme-rules.js").read_text(encoding="utf-8")


def test_the_preview_clears_the_columns_class_before_any_early_return():
    text = (JS / "documents-preview.js").read_text(encoding="utf-8")
    body = text[text.index("function renderDocPreview") :]
    assert body.index('remove("doc-body-cols-2", "doc-body-cols-3")') < body.index("return docPreviewDiagram(preview)")
