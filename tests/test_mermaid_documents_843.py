"""A document the agent writes holds only Mermaid that would draw (L-chat-843): the same check `render_mermaid` runs."""

from __future__ import annotations

from tessellate.ai import tools
from tessellate.core.database import Document


def test_create_document_refuses_a_diagram_that_would_not_draw(session):
    broken = "# Plan\n\n```mermaid\nflowchart TD\n  A -->\n```\n"
    out = tools.execute_tool(session, "create_document", {"title": "Plan", "content": broken})
    assert "would not draw" in out["error"] and "nothing after" in out["error"]
    assert session.query(Document).count() == 0
    fixed = broken.replace("A -->", "A --> B")
    assert "error" not in tools.execute_tool(session, "create_document", {"title": "Plan", "content": fixed})


def test_edit_document_judges_only_the_fences_it_changes(session):
    old = "# Plan\n\n```mermaid\nflowchart TD\n  A -->\n```\n"
    doc = Document(title="Plan", content=old)
    session.add(doc)
    session.commit()
    elsewhere = tools.execute_tool(session, "edit_document", {"document_id": doc.id, "content": old + "More words.\n"})
    assert "error" not in elsewhere, elsewhere
    worse = tools.execute_tool(session, "edit_document", {"document_id": doc.id, "content": old.replace("A -->", "A --> (") })
    assert "would not draw" in worse["error"]
