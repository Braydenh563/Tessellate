"""Source text: the panel's ids and the renderer it draws answers with are read from index.html and documents-ai.js, because the DOM is only built in a browser (the running-app measurements are in the row's report). L-documents-300."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_panel_has_the_mode_control_and_the_thread_ids():
    panel = INDEX[INDEX.index('id="doc-ai-panel"'):]
    panel = panel[: panel.index("</script>")]
    for ident in ("doc-ai-mode", "doc-ai-ask-block", "doc-ai-thread", "doc-ai-ask-head", "doc-ai-mode-help"):
        assert len(re.findall(rf'id="{ident}"', panel)) == 1, ident
    assert re.search(r'id="doc-ai-mode"[^>]*class="segmented-control seg-fill"', panel)
    assert 'name="doc-ai-mode" value="edit"' in panel and 'name="doc-ai-mode" value="ask"' in panel
    assert 'data-help-for="doc-ai-mode-help"' in panel
    thread = re.search(r'id="doc-ai-thread"[^>]*>', panel).group(0)
    assert 'role="log"' in thread and "style=" not in panel[panel.index("doc-ai-mode"):]


def test_ask_mode_renders_through_the_markdown_renderer_never_innerhtml():
    code = (ROOT / "frontend" / "js" / "documents-ai.js").read_text(encoding="utf-8")
    ask = code[code.index("function docAiAskRender"):]
    assert "renderMarkdown(" in ask and "innerHTML" not in code
    assert "kebabMenu(" in code
