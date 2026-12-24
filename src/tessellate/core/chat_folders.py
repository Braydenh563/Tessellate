"""The chat sidebar's folders (L-chat-300). A chat's `folder` is a name on its row; this adds
the names that hold no chat yet (a folder just made with +), kept in one preference so an empty
folder survives a reload. A folder exists while a chat wears its name or the preference lists it.

A folder made in a private space is that space's: its name waits sealed under the vault key in a
list of the space's own, read only where the space is open (L-general-3833)."""

from __future__ import annotations

import json
from collections.abc import Iterable

from tessellate.core import crypto, vault

KEY = "chat_folders"
#: Space id to its folder names, one sealed JSON list each.
PRIVATE_KEY = "chat_folders_private"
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


def _sealed_lists(config) -> dict[str, str]:  # noqa: ANN001
    stored = config.get_preference(PRIVATE_KEY, None)
    return stored if isinstance(stored, dict) else {}


def private_kept(config, space_id: str) -> list[str]:  # noqa: ANN001
    """A private space's own folder names; none while the vault is locked."""
    key, sealed = vault.key(), _sealed_lists(config).get(space_id)
    if key is None or not isinstance(sealed, str):
        return []
    try:
        names = json.loads(crypto.decrypt(key, sealed))
    except (crypto.DecryptionError, ValueError):
        return []
    return [clean_name(n) for n in names if isinstance(n, str) and clean_name(n)] if isinstance(names, list) else []


def private_save(config, space_id: str, names: Iterable[str]) -> None:  # noqa: ANN001
    """Keep these as the space's own names. Changes nothing without the key: they are never kept in clear."""
    key = vault.key()
    if key is None:
        return
    lists = {k: v for k, v in _sealed_lists(config).items() if k != space_id}
    names = sorted({n.casefold(): n for n in names}.values(), key=str.casefold)
    if names:
        lists[space_id] = crypto.encrypt(key, json.dumps(names))
    if lists != _sealed_lists(config):
        config.set_preference(PRIVATE_KEY, lists)


def private_spaces(config) -> list[str]:  # noqa: ANN001
    """The spaces that have a list of their own."""
    return list(_sealed_lists(config))


def claim(config, space_id: str, names: set[str]) -> None:  # noqa: ANN001
    """The space is private: the names only its own chats wear leave the plain list for its sealed one."""
    mine = [n for n in kept(config) if n in names]
    if mine and vault.key() is not None:
        private_save(config, space_id, [*private_kept(config, space_id), *mine])
        save(config, [n for n in kept(config) if n not in names])


def release(config, space_id: str) -> None:  # noqa: ANN001
    """The space is ordinary again, and so are its folder names."""
    mine = private_kept(config, space_id)
    if mine:
        save(config, [*kept(config), *mine])
        private_save(config, space_id, [])


def known(config, used: set[str], spaces: Iterable[str] = ()) -> list[str]:  # noqa: ANN001
    """Every folder: the kept names, those of the open private `spaces`, and those a chat wears, A to Z."""
    own = [name for space in spaces for name in private_kept(config, space)]
    return sorted({*kept(config), *own, *used}, key=str.casefold)


def unused_name(taken: set[str], base: str = "New folder") -> str:
    """`base`, or `base 2`, `base 3`... the first not in `taken` (compared without case)."""
    low = {t.casefold() for t in taken}
    if base.casefold() not in low:
        return base
    n = 2
    while f"{base} {n}".casefold() in low:
        n += 1
    return f"{base} {n}"
