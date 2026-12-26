"""Source text: the bar is static markup. L-general-1775 (owner): the note bar (capture and edit are one strip) offers what notes render."""

from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "frontend/index.html").read_text()


def test_note_bar_has_numbered_list_heading_and_quote_but_no_document_only_tools():
    i = HTML.index('id="note-toolbar"')
    bar = HTML[i : HTML.index("</div>", HTML.index('data-ask="1"', i))]
    for tool in ("bold", "italic", "ol", "ul", "task", "h2", "quote", "link", "symbol", "equation"):
        assert f'data-md="{tool}"' in bar, tool
    for only in ("align-left", "annotate", "underline", "sup", "sub"):
        assert f'data-md="{only}"' not in bar, only
