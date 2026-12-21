"""Source text: the menu is built in a classic script's closure on a drawn figure; its wiring is read as text.

L-documents-308: a drawn diagram in a Chat or Ask reply, and one in a document's
Live view, copy or save the picture from the figure. Measured before: a reply's
diagram had only Open as a diagram, and the Live figure only Edit as blocks and
Save to Library; the exports were in the builder's ... menu alone."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
MENU = (JS / "mermaid-figure-menu.js").read_text(encoding="utf-8")


def test_the_menu_offers_the_builder_exports():
    for row, how in (("Copy as picture", "picture"), ("Download as .png", "png"), ("Download as .svg", "svg"), ("Copy as Mermaid", "mermaid")):
        assert f'{row}", "{how}"' in MENU, row
    assert 'kebabMenu(' in MENU and '"Diagram actions"' in MENU


def test_the_exports_load_their_modules_first():
    assert 'await ensureModule("library")) && (await ensureModule("diagramEmbed")) && diagramModel.embed.out(' in MENU


def test_it_loads_with_the_mermaid_bundle_after_the_draw():
    lazy = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert '"/js/mermaid-draw.js", "/js/mermaid-lazy-draw.js", "/js/mermaid-figure-menu.js"]' in lazy


def test_a_reply_and_a_live_figure_both_get_it():
    assert "figure.after(mermaidFill.menu(source, open));" in (JS / "mermaid-draw.js").read_text(encoding="utf-8")
    live = (JS / "documents-mermaid.js").read_text(encoding="utf-8")
    assert 'mermaidFill.menu(this.source, null, currentDoc?.title)' in live
    assert 'wrap.querySelector(".md-mermaid-menu") ||' in live
