"""A structural check of Mermaid source, in Python (L-chat-844, L-chat-843).

The browser draws Mermaid; the server has no browser, so this catches what makes a
diagram refuse to draw without drawing it: no known diagram header, an unclosed bracket or
quote, an arrow with nothing at one end, a `subgraph` or block never closed, a sequence
message with no text, a pie slice that is not `"label" : number`. It is deliberately not
a full grammar: a diagram it passes can still fail in the browser on a rarer rule, and one
it refuses is one the browser would refuse too. The agent's `render_mermaid` tool and the
document writes (`create_document`, `edit_document`) share `check` and `fences`."""

from __future__ import annotations

import re

_HEADERS = (
    "flowchart", "graph", "sequenceDiagram", "classDiagram", "classDiagram-v2", "stateDiagram", "stateDiagram-v2", "erDiagram",
    "gantt", "pie", "journey", "mindmap", "timeline", "gitGraph", "quadrantChart", "xychart-beta", "xychart", "kanban",
    "requirementDiagram", "sankey-beta", "block-beta", "architecture-beta", "packet-beta", "C4Context", "C4Container", "C4Component",
)
_DIRECTIONS = {"TD", "TB", "BT", "LR", "RL"}
_OPEN, _CLOSE = "([{", ")]}"
_FENCE = re.compile(r"^```[ \t]*mermaid[^\n]*\n([\s\S]*?)\n```[ \t]*$", re.M)
_FRONT = re.compile(r"^---[ \t]*\n[\s\S]*?\n---[ \t]*(?:\n|$)")
_ARROW = r"(?:<?-{2,}>?|<?={2,}>?|<?-\.+-?>?|--[ox]|~{3,})"
_DANGLING_END = re.compile(rf"{_ARROW}\s*(?:\|[^|]*\|)?\s*$")
_DANGLING_START = re.compile(rf"^\s*{_ARROW}")
_SEQ_BLOCKS = {"loop", "alt", "opt", "par", "critical", "break", "rect", "box"}
_SEQ_MIDDLE = {"else", "and", "option"}
#: A sequence message arrow; `--?>` reads both `-->` and `->`, longest first.
_SEQ_ARROW = re.compile(r"(-->>|->>|--x|-x|--\)|-\)|--?>)")


def fences(text: str) -> list[str]:
    """The source of each ```mermaid fence in a document."""
    return [m.group(1) for m in _FENCE.finditer(text or "")]


def _scan(line: str) -> str | None:
    """The first bracket or quote fault in one line, else None."""
    stack: list[str] = []
    quoted = False
    for ch in re.sub(r"(?<=\w)>(?=[^\[\]]*\])", "[", line):  # `A>text]` is the flag shape
        if ch == '"':
            quoted = not quoted
        elif quoted:
            continue
        elif ch in _OPEN:
            stack.append(_CLOSE[_OPEN.index(ch)])
        elif ch in _CLOSE:
            if not stack or stack.pop() != ch:
                return f"“{ch}” closes nothing here"
    if quoted:
        return "a quote is never closed"
    if stack:
        return f"“{_OPEN[_CLOSE.index(stack[-1])]}” is never closed"
    return None


def _flowchart(lines: list[tuple[int, str]], direction: str) -> tuple[int, str] | None:
    if direction and direction.upper() not in _DIRECTIONS:
        return lines[0][0], f"“{direction}” is not a direction; use TD, TB, BT, LR or RL"
    open_groups: list[int] = []
    for n, text in lines[1:]:
        word = text.split(None, 1)[0]
        if word == "subgraph":
            open_groups.append(n)
            continue
        if word == "end":
            if not open_groups:
                return n, "“end” closes no subgraph"
            open_groups.pop()
            continue
        if word in ("classDef", "class", "style", "linkStyle", "click", "direction"):
            continue
        for part in re.split(r";(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)", text):
            bare = re.sub(r'"[^"]*"|\[[^\]]*\]|\([^)]*\)|\{[^}]*\}', "", part).strip()
            if not bare:
                continue
            if _DANGLING_START.match(bare):
                return n, "an arrow has nothing before it"
            if _DANGLING_END.search(bare):
                return n, "an arrow has nothing after it"
    return (open_groups[-1], "this subgraph is never closed with “end”") if open_groups else None


def _sequence(lines: list[tuple[int, str]]) -> tuple[int, str] | None:
    depth: list[int] = []
    for n, text in lines[1:]:
        word = text.split(None, 1)[0]
        if word in _SEQ_BLOCKS:
            depth.append(n)
        elif word in _SEQ_MIDDLE and not depth:
            return n, f"“{word}” is outside any block"
        elif word == "end":
            if not depth:
                return n, "“end” closes no block"
            depth.pop()
        elif _SEQ_ARROW.search(text) and not re.match(r"(?:participant|actor|Note|note|activate|deactivate|autonumber|title|create|destroy|link|links)\b", text):
            before, colon, _said = text.partition(":")
            if not colon or not _SEQ_ARROW.search(before):
                return n, "a message needs “:” and its text after the arrow"
    return (depth[-1], "this block is never closed with “end”") if depth else None


def _pie(lines: list[tuple[int, str]]) -> tuple[int, str] | None:
    slices = 0
    for n, text in lines[1:]:
        if text.startswith(("title", "showData")):
            continue
        if not re.fullmatch(r'"[^"]+"\s*:\s*-?\d+(?:\.\d+)?', text):
            return n, "a pie slice is written “\"label\" : number”"
        slices += 1
    return None if slices else (lines[0][0], "a pie needs at least one slice")


def _braces(lines: list[tuple[int, str]]) -> tuple[int, str] | None:
    depth: list[int] = []
    for n, text in lines[1:]:
        for ch in re.sub(r'"[^"]*"', "", text):
            if ch == "{":
                depth.append(n)
            elif ch == "}":
                if not depth:
                    return n, "“}” closes nothing"
                depth.pop()
    return (depth[-1], "“{” is never closed") if depth else None


def _lines(source: str) -> list[tuple[int, str]]:
    """The statements of the source as (line number, text): fence, front matter, blanks and `%%` comments out."""
    text = str(source or "").replace("\r", "")
    fenced = _FENCE.search(text) if text.lstrip().startswith("```") else None
    text = fenced.group(1) if fenced else text
    skipped = 0
    if front := _FRONT.match(text.lstrip("\n")):
        skipped = front.group(0).count("\n")
        text = text.lstrip("\n")[front.end():]
    rows = [(i + 1 + skipped, raw.strip()) for i, raw in enumerate(text.split("\n"))]
    return [(n, t) for n, t in rows if t and not t.startswith("%%")]


def _fault(kind: str, lines: list[tuple[int, str]]) -> tuple[int, str] | None:
    """The first fault the kind's own rules find, as (line, sentence)."""
    if kind in ("flowchart", "graph"):  # the other kinds use brackets and braces in ways one line cannot judge
        for n, t in lines[1:]:
            if message := _scan(t):
                return n, message
        parts = lines[0][1].rstrip(";").split()
        return _flowchart(lines, parts[1] if len(parts) > 1 else "")
    if kind == "sequenceDiagram":
        return _sequence(lines)
    if kind == "pie":
        return _pie(lines)
    if kind.startswith(("classDiagram", "stateDiagram", "requirement")):
        return _braces(lines)
    if len(lines) < 2 and kind in ("mindmap", "gantt", "journey", "timeline", "gitGraph", "kanban"):
        return lines[0][0], f"a {kind} needs at least one line after its header"
    return None


def check(source: str) -> dict:
    """`{"valid": True, "kind": ...}` or `{"valid": False, "error": ..., "line": n}`; lines count from the source's first."""
    lines = _lines(source)
    if not lines:
        return {"valid": False, "error": "the diagram is empty", "line": 1}
    head = lines[0][1].split(None, 1)[0].rstrip(";")
    kind = head if head in _HEADERS else None
    if kind is None:
        return {"valid": False, "error": f"it starts with “{head[:30]}”; a diagram starts with one of flowchart, sequenceDiagram, classDiagram, stateDiagram-v2, erDiagram, gantt, pie, journey, mindmap, timeline, gitGraph", "line": lines[0][0]}
    if fault := _fault(kind, lines):
        return {"valid": False, "error": fault[1], "line": fault[0], "kind": kind}
    return {"valid": True, "kind": kind}


def refusal(text: str, before: str = "") -> str | None:
    """The sentence for the first ```mermaid fence in `text` that would not draw, else None.
    A fence already in `before` (the text being edited) is not judged: an edit elsewhere must not be refused for it."""
    old = set(fences(before))
    for number, source in enumerate(fences(text), 1):
        if source in old:
            continue
        result = check(source)
        if not result["valid"]:
            return f"The mermaid diagram {number} would not draw: {result['error']} (line {result['line']} of the diagram). Fix it and send the document again."
    return None
