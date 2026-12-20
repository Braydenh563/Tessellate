"""The Mermaid structural check, the render_mermaid tool and its tool (L-chat-844)."""

from __future__ import annotations

import pytest

from tessellate.ai import mermaid_check, tools
from tessellate.core.database import Document

GOOD = {
    "flowchart": "flowchart LR\n  A[Start] --> B{Ok?}\n  B -->|yes| C((Done))\n  B -- no --> A\n  subgraph s\n    D>flag]\n  end",
    "sequence": "sequenceDiagram\n  participant A\n  A->>B: hello\n  alt ok\n    B-->>A: yes\n  else no\n    B-->>A: no\n  end",
    "class": "classDiagram\n  class Animal {\n    +name\n  }\n  Animal <|-- Dog",
    "state": "stateDiagram-v2\n  [*] --> Still\n  state Moving {\n    [*] --> Slow\n  }",
    "er": "erDiagram\n  CUSTOMER ||--o{ ORDER : places",
    "pie": 'pie title Pets\n  "Dogs" : 386\n  "Cats" : 85.5',
    "gantt": "gantt\n  dateFormat YYYY-MM-DD\n  section A\n  Task :a1, 2026-01-01, 3d",
    "front matter": "---\ntitle: x\n---\nflowchart TD\n  A --> B",
    "fenced": "```mermaid\nflowchart TD\n  A --> B\n```",
}
BAD = {
    "no header": ("A --> B", "starts with"),
    "empty": ("  \n", "empty"),
    "bad direction": ("flowchart UP\n  A --> B", "direction"),
    "unclosed bracket": ("flowchart TD\n  A[Start --> B", "never closed"),
    "stray close": ("flowchart TD\n  A --> B]", "closes nothing"),
    "open quote": ('flowchart TD\n  A["Start --> B', "quote"),
    "arrow no target": ("flowchart TD\n  A -->", "nothing after"),
    "arrow no source": ("flowchart TD\n  --> B", "nothing before"),
    "subgraph open": ("flowchart TD\n  subgraph s\n  A --> B", "subgraph"),
    "stray end": ("flowchart TD\n  A --> B\n  end", "closes no subgraph"),
    "message no text": ("sequenceDiagram\n  A->>B", "message"),
    "block open": ("sequenceDiagram\n  loop x\n  A->>B: hi", "never closed"),
    "pie slice": ("pie\n  Dogs 5", "pie slice"),
    "class brace": ("classDiagram\n  class A {\n    +x", "never closed"),
}


@pytest.mark.parametrize("name", GOOD)
def test_good_diagrams_pass(name):
    assert mermaid_check.check(GOOD[name])["valid"], mermaid_check.check(GOOD[name])


@pytest.mark.parametrize("name", BAD)
def test_broken_diagrams_say_what_and_where(name):
    source, words = BAD[name]
    result = mermaid_check.check(source)
    assert not result["valid"] and words in result["error"], result
    assert result["line"] >= 1


def test_the_line_counts_past_front_matter():
    assert mermaid_check.check("---\ntitle: x\n---\nflowchart TD\n  A -->")["line"] == 5


def test_render_mermaid_answers_without_writing(session):
    ok = tools.execute_tool(session, "render_mermaid", {"source": GOOD["flowchart"]})
    assert ok["valid"] is True and ok["kind"] == "flowchart"
    bad = tools.execute_tool(session, "render_mermaid", {"source": "flowchart TD\n  A -->"})
    assert bad["valid"] is False and bad["line"] == 2 and "nothing after" in bad["problem"]
    assert "error" in tools.execute_tool(session, "render_mermaid", {"source": " "})
    assert session.query(Document).count() == 0
