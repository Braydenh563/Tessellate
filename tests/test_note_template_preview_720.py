"""Source text: the preview is drawn by the browser's note renderer, so the sweep measured it; this pins the wiring. L-chat-720: the Capture box's template picker shows the note as it will read."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "frontend" / "js" / "note-templates.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")


def test_the_preview_goes_through_the_note_renderer_not_text_content() -> None:
    body = JS.split("function showNoteTemplatePreview(", 1)[1].split("\n  }\n", 1)[0]
    assert "renderMarkdown(page, noteTemplateFill(template)" in body
    assert "textContent" not in body
    # the preview is still the text the button writes
    assert "noteTemplateFill(template)" in body


def test_every_built_in_has_a_glyph_and_a_description() -> None:
    caps = (ROOT / "frontend" / "js" / "capture-ask.js").read_text(encoding="utf-8")
    names = [line.split('"')[1] for line in caps.split("const BUILTIN_TEMPLATES = [", 1)[1].split("\n];", 1)[0].splitlines() if 'name: "' in line]
    assert len(names) == 12
    for name in names:
        assert f'"{name}": "' in JS, name
        assert f'name: "{name}", description: "' in caps, name


def test_a_row_is_a_glyph_a_name_and_a_line_and_the_bar_is_not_drawn() -> None:
    assert "note-template-glyph" in JS and "note-template-choice" in JS
    #: The glyph leads the name from inside it, so the row needs no layout rule of its own (boot CSS budget).
    assert "name.append(glyph, ` ${template.name}`)" in JS
    assert ".note-template-page .code-bar {\n  display: none;" in CSS
    assert "note-template-text" not in CSS and "note-template-text" not in JS
