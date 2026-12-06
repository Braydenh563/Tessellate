"""Pick the model by task (L-chat-280, the hub's decision of 2026-11-30).

An opt-in switch, `pick_model_by_task`, default off: with it on and two or more
chat-capable models installed, a simple turn runs on the utility (small)
model and a complex one on the chat model. Pure functions only; the route
decides whether the switch applies (a pinned model always wins).
"""

from __future__ import annotations

import re

from tessellate.ai.model_manager import is_chat_capable, is_installed_name

#: A turn scoring this much or more is complex and keeps the chat model.
COMPLEX_AT = 2

#: Words that ask for work across notes or tools, not a one-line answer.
_TOOL_WORDS = re.compile(
    r"\b(search|find all|list all|compare|summari[sz]e|analy[sz]e|draft|write|rewrite|"
    r"create|edit|merge|organi[sz]e|plan|step by step|explain why|across|every note)\b",
    re.I,
)


def task_complexity(prompt: str) -> int:
    """A small integer for how much a prompt asks: length, questions, code, tool words."""
    text = prompt or ""
    score = 0
    if len(text) > 600:
        score += 2
    elif len(text) > 240:
        score += 1
    questions = text.count("?")
    if questions >= 3:
        score += 2
    elif questions == 2:
        score += 1
    if "```" in text:
        score += 3
    score += min(len(_TOOL_WORDS.findall(text)), 2)
    return score


def pick_model(prompt: str, chat: str, utility: str, installed: list[dict]) -> str:
    """The model for this prompt, or "" to leave routing as it is.

    Needs 2+ chat-capable installed models, a utility model that is installed
    and differs from the chat model; a simple prompt then gets the utility
    model. A complex one keeps the chat model, so "" too.
    """
    capable = [m for m in installed if m.get("name") and is_chat_capable(str(m["name"]))]
    if len(capable) < 2 or not utility or not chat or utility == chat:
        return ""
    if not (is_installed_name(utility, capable) and is_installed_name(chat, capable)):
        return ""
    return utility if task_complexity(prompt) < COMPLEX_AT else ""
