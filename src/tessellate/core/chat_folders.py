"""The chat sidebar's folders (L-chat-300). A chat's `folder` is a name on its row; this adds
the names that hold no chat yet (a folder just made with +), kept in one preference so an empty
folder survives a reload. A folder exists while a chat wears its name or the preference lists it."""

from __future__ import annotations

KEY = "chat_folders"
NAME_MAX = 60


def clean_name(raw: str) -> str:
    """One line, single spaces, at most `NAME_MAX` characters."""
    return " ".join(str(raw or "").split())[:NAME_MAX]


def kept(config) -> list[str]:  # noqa: ANN001
    stored = config.get_preference(KEY, None)
    names = stored if isinstance(stored, list) else []
    return [clean_name(n) for n in names if isinstance(n, str) and clean_name(n)]


def save(config, names: list[str]) -> list[str]:  # noqa: ANN001
    unique: dict[str, str] = {}
    for name in names:
        unique.setdefault(name.casefold(), name)
    ordered = sorted(unique.values(), key=str.casefold)
    config.set_preference(KEY, ordered)
    return ordered


def known(config, used: set[str]) -> list[str]:  # noqa: ANN001
    """Every folder: the kept names plus those a chat wears, A to Z."""
    return sorted({*kept(config), *used}, key=str.casefold)


def unused_name(taken: set[str], base: str = "New folder") -> str:
    """`base`, or `base 2`, `base 3`... the first not in `taken` (compared without case)."""
    low = {t.casefold() for t in taken}
    if base.casefold() not in low:
        return base
    n = 2
    while f"{base} {n}".casefold() in low:
        n += 1
    return f"{base} {n}"
