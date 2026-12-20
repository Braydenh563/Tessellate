"""The one question a task with no list and no day asks: where it goes, not when (L-chat-763).

"add a task: buy golf tees" is a line to keep before it is a time to be reminded at. Both ways are said as
sentences the person can send back as they are."""

from __future__ import annotations


def ask(said: str) -> str:
    said = " ".join(said.split()).rstrip(".")
    return (
        f"Where should “{said[:60]}” go: onto a list (say “add {said[:60]} to my to do list”) "
        f"or a reminder at a time (say “remind me tomorrow at 9 to {said[:60]}”)?"
    )
