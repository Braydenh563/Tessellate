"""Source text: the reply fold and the suggested questions live in the page's scripts, with no runtime here.

The Guide never folds an answer away behind its own ending. The owner's picture (2026-12-26): "What can Atlas change in my notebook?",
asked with no model, showed one row ("... 365 words") with only the closing
lines open. The answer was one comma list long enough for the reply's
wall-of-text fold, which took the lead and left the ending.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai import act_registry, capability, commands, guide_intent, help_chat

ROOT = Path(__file__).resolve().parents[1]
HELP_JS = (ROOT / "frontend" / "js" / "help-chat.js").read_text(encoding="utf-8")
KIT_JS = (ROOT / "frontend" / "js" / "reply-kit.js").read_text(encoding="utf-8")
CHAT_JS = (ROOT / "frontend" / "js" / "chat.js").read_text(encoding="utf-8")

#: The length at which a block of a composed reply folds, read where it is set.
FOLD_AT = int(re.search(r"const REPLY_FOLD_CHARS = (\d+);", KIT_JS).group(1))
CHIP = "What can Atlas change in my notebook?"


def _table(name: str, end: str) -> list[str]:
    block = HELP_JS[HELP_JS.index(f"const {name} = ") :]
    return re.findall(r'"([^"]+)"', block[: block.index(end)])


def _suggested() -> list[tuple[str, str | None]]:
    """Every question the Guide offers, with a tab it is offered on."""
    out = [(question, None) for question in _table("ATLAS_STARTERS", "\n];")]
    per_tab = HELP_JS[HELP_JS.index("const ATLAS_TAB_STARTERS = {") :]
    for tab, row in re.findall(r"^  (\w+): \[(.*)\],$", per_tab[: per_tab.index("\n};")], re.M):
        out += [(question, tab) for question in re.findall(r'"([^"]+)"', row)]
    assert f'atlasSuggestion("{CHIP}"' in CHAT_JS
    return [*out, (CHIP, "chat"), ("help", "graph"), ("what should I ask", "chat"), ("how do I use the app", None)]


def _walls(markdown: str) -> list[str]:
    """The blocks long enough to fold, outside a press (a fold written as one)."""
    plain = re.sub(r"(?m)^>.*\n?", "", markdown)
    blocks = [b for b in re.split(r"\n\s*\n|\n(?=[-#] )", plain) if b.strip()]
    return [b for b in blocks if len(b) >= FOLD_AT]


def test_no_suggested_question_is_answered_with_a_wall():
    asked = _suggested()
    assert len(asked) >= 20
    bad = []
    for question, tab in asked:
        said = help_chat.offline_answer(question, tab)
        bad += [(question, len(wall)) for wall in _walls(said["content"])]
    assert not bad


def test_every_answer_the_greeting_and_the_asks_lead_to_is_open_too():
    """The chips under an answer ask the Guide again."""
    seen, queue = set(), [(q, t) for q, t in _suggested()]
    while queue:
        question, tab = queue.pop()
        if question in seen:
            continue
        seen.add(question)
        said = help_chat.offline_answer(question, tab)
        assert not _walls(said["content"]), question
        if said.get("asks_to") == "guide":
            queue += [(ask, tab) for ask in said["asks"]]


def test_what_atlas_can_change_is_a_few_grouped_lines_with_the_rest_behind_a_press():
    said = help_chat.offline_answer(CHIP, "chat")["content"]
    shown, press = said.split("> [!toggle]-", 1)
    lines = [line for line in shown.splitlines() if line.startswith("- ")]
    assert 4 <= len(lines) <= 10, lines
    assert all(len(line) <= 120 for line in lines), lines
    assert "Undo" in shown and "confirm" in shown
    for act in act_registry.ACTS.values():
        if act.writes and act.intent not in act_registry.UNDOING:
            assert act.label in press, act.label
    #: Nothing of the answer comes after the press.
    assert all(line.startswith(">") or not line.strip() for line in press.splitlines()[1:])


def test_the_model_less_capability_line_has_the_same_shape():
    line = commands.CAPABILITY_LINE
    assert not _walls(line) and "> [!toggle]-" in line
    assert capability.answer(CHIP) == guide_intent.changes_line(CHIP)


def test_a_reply_never_folds_its_opening_block():
    """A long block folds only when something of the answer is shown before it."""
    body = KIT_JS[KIT_JS.index("function replyFoldLong(") :]
    body = body[: body.index("\n  }\n")]
    assert "block === answer.firstElementChild" in body
