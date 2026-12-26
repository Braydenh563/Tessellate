"""The space an imported note goes back to (L979, L-world-class-871): a space of the exported name and
privacy already here, else one made now. Split from export_folder.py, which is at its size cap (L624).

A synced note, document or board takes the same way (L-general-3190), but keeps its space's id (`sent`, `land`)."""

from __future__ import annotations

import re

from tessellate.core import paths


def space_for(session, space: object, made: dict) -> str | None:  # noqa: ANN001
    """The id of the space a note was exported from: a space of that name and
    privacy already here, else one made now (L979). None keeps the note in the
    space open. A private space, found or made, is only used with the vault
    open; locked, its note stays in the open space, sealed as it came."""
    from tessellate.core import vault
    from tessellate.core.database import Space
    from tessellate.entry.cleantext import clean_name, name_key

    if not isinstance(space, dict):
        return None
    private = bool(space.get("is_private"))
    if not clean_name(space.get("name")):
        return vault_space(session, made) if private else None
    name = clean_name(space["name"])[:60]
    key = (name_key(name), private)
    if key not in made:
        found = next((sp for sp in session.query(Space) if (name_key(sp.name), bool(sp.is_private)) == key), None)
        if private and vault.key() is None:
            made[key] = None
        elif found is None and key[0] in _EVERY:
            made[key] = None
        else:
            made[key] = (found or new_space(session, name, space, private)).id
    return made[key]


def place_in(session, row, record: dict, made: dict, said: list[str]) -> bool:  # noqa: ANN001
    """The space the row came from. One from a private space goes into a
    private space or nowhere: it would be written readable anywhere else."""
    space = record.get("space")
    private = isinstance(space, dict) and bool(space.get("is_private"))
    opened = session.info.get("workspace_id")
    where = space_for(session, space, made) if private or opened in (None, "default", "all") else None
    if where is not None:
        row.workspace_id = where
    elif private:
        said.append("a chat, reminder, file or link from a private space: unlock your private spaces and import again")
    return where is not None or not private


def vault_space(session, made: dict) -> str | None:  # noqa: ANN001
    """A sealed note exported without its space's name (L-world-class-871):
    the first private space here, made ("Private") when there is none; with
    the vault locked, the open space."""
    from tessellate.core import vault
    from tessellate.core.database import Space

    if vault.key() is None:
        return None
    if None not in made:
        found = session.query(Space).filter(Space.is_private.is_(True)).order_by(Space.id).first()
        made[None] = (found or new_space(session, "Private", {}, True)).id
    return made[None]


def new_space(session, name: str, space: dict, private: bool, wanted: str = ""):  # noqa: ANN001, ANN202
    """A space made for an imported note: an unused ascii id (`wanted` when it is one), the exported icon if it is one."""
    from tessellate.core.database import Space

    taken = {sp.id for sp in session.query(Space)} | {"all", "default"}
    base, n = paths.slug(wanted or name, 49, ascii_only=True, fallback="space"), 2
    candidate = base
    while candidate in taken:
        suffix = f"-{n}"
        candidate, n = f"{base[: 49 - len(suffix)]}{suffix}", n + 1
    icon = space.get("icon") if isinstance(space.get("icon"), str) and re.fullmatch(r"ph-[a-z0-9-]{1,40}", space["icon"]) else "ph-circles-four"
    found = Space(id=candidate, name=name, icon=icon, is_private=private)
    session.add(found)
    session.flush()
    return found


HOME = "default"
#: What a space may not be called: the picker's own words.
_EVERY = {"all", "all spaces", "everything"}


def sent(session, space_id: str | None) -> dict:  # noqa: ANN001
    """The space part of a synced item's state: its id, and the name and look to make it with where there is none.
    A private space is not named, nor its id, which is made from its name."""
    from tessellate.core.database import Space

    space = session.get(Space, space_id) if space_id not in (None, HOME) else None
    if space is None or space.is_private:
        return {"space": HOME}
    return {"space": space.id, "space_named": {"name": space.name, "icon": space.icon, "hidden": bool(space.hidden_from_all)}}


def here(session, item: dict):  # noqa: ANN001, ANN201
    """The space here a synced item belongs in, by id or else by name; None when there is none."""
    from tessellate.core.database import Space
    from tessellate.entry.cleantext import name_key

    found = session.get(Space, item["space"]) if isinstance(item.get("space"), str) else None
    named = item.get("space_named")
    key = name_key(named["name"]) if isinstance(named, dict) and isinstance(named.get("name"), str) else ""
    if found is not None or not key:
        return found
    return next((sp for sp in session.query(Space).order_by(Space.id) if name_key(sp.name) == key), None)


def closed(session, item: dict) -> bool:  # noqa: ANN001
    """The item would land in a private space here, and nothing can be sealed while the notebook is locked."""
    from tessellate.core import vault

    found = here(session, item)
    return found is not None and bool(found.is_private) and vault.key() is None


def land(session, item: dict) -> str:  # noqa: ANN001
    """The id of the space a synced item goes to, made now if it is not here; the default space when it came without
    a name (an older version) or with one no space may have."""
    from tessellate.entry.cleantext import clean_name, name_key

    found = here(session, item)
    if found is not None:
        return found.id
    named, wanted = item.get("space_named"), item.get("space")
    name = clean_name(named["name"])[:60] if isinstance(named, dict) and isinstance(named.get("name"), str) else ""
    if not name or name_key(name) in _EVERY or not isinstance(wanted, str) or wanted == HOME:
        return HOME
    made = new_space(session, name, named, False, wanted)
    made.hidden_from_all = named.get("hidden") is True
    session.flush()
    return made.id
