"""render_mermaid: the agent checks Mermaid source before it writes it (L-chat-844).

Nothing is saved or drawn: the answer is `valid` or the parse error with its line, from
`ai/mermaid_check`, the same check `create_document` and `edit_document` run on a
document's ```mermaid fences (L-chat-843)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai import mermaid_check
from tessellate.ai.tools._common import ToolError, ToolSpec

MAX_SOURCE_CHARS = 20_000


def _render_mermaid(session: Session, args: dict) -> dict:
    source = str(args.get("source") or "")
    if not source.strip():
        raise ToolError("Send the Mermaid text in `source`.")
    if len(source) > MAX_SOURCE_CHARS:
        raise ToolError(f"That diagram is too long to check ({len(source):,} characters, limit {MAX_SOURCE_CHARS:,}).")
    result = mermaid_check.check(source)
    if result["valid"]:
        return {"valid": True, "kind": result["kind"], "label": f"ph:tree-structure The {result['kind']} diagram parses"}
    return {"valid": False, "problem": result["error"], "line": result["line"], "label": f"ph:warning The diagram would not draw: {result['error']}"}


RENDER_MERMAID_SPEC = ToolSpec(
    "render_mermaid",
    "Check Mermaid source before saving it: valid, or the error and line. Writes nothing.",
    {"type": "object", "properties": {"source": {"type": "string", "description": "The Mermaid text, with or without its ```mermaid fence"}}, "required": ["source"]},
    _render_mermaid,
    skill_only=True,
)
