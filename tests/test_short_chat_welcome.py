"""Source text: boxes are measured in a browser (390x460, 1280x480, 2026-12-27); these hold the two rules measured."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _short_blocks(name: str) -> list[tuple[str, str]]:
    text = re.sub(r"/\*.*?\*/", "", (CSS / name).read_text(encoding="utf-8"), flags=re.S)
    return re.findall(r"^@media ([^{]*max-height: 499\.98px[^{]*)\{(.*?)^\}", text, re.S | re.M)


def test_the_title_clears_the_emblem_in_the_corner():
    """With `--space-8` of padding the 2rem mark overlapped the words by 2px at 390x460."""
    bodies = " ".join(body for _, body in _short_blocks("02-chat-graph.css"))
    assert re.search(r"#chat-empty-emblem \{[^}]*position: absolute;[^}]*width: 2rem;", bodies)
    assert re.search(r"\.empty-title \{[^}]*padding-inline: calc\(2rem \+ var\(--space-2\)\);", bodies)


def test_only_a_phone_hides_the_model_notice_over_the_empty_chat():
    """1280x480 has room for the notice and all four starters."""
    queries = [query.strip() for query, body in _short_blocks("09-editor.css") if ".chat-empty) #chat-offline" in body]
    assert queries == ["(max-width: 599.98px) and (max-height: 499.98px)"]
