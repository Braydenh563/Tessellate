"""The folders imported notes were kept in, as the categories they are filed under (L-general-4632).

A leaf: `app_import` and `importer` both read it, and neither may import the other."""

from __future__ import annotations

from tessellate.entry.cleantext import CATEGORY_NAME_MAX

#: Folder names an app gives everything, which say nothing about a note.
_SAYS_NOTHING = frozenset({
    "notes", "inbox", "untitled", "notebook", "export", "imported", "archive", "all", "general", "misc", "other",
    "my notes", "my notebook", "first notebook", "all notes", "imported notes", "quick notes", "on my mac", "on my iphone", "icloud",
})


def folders_of(names: list[str]) -> dict[str, str]:
    """The folders each file sat in, as one name ("Uni/Biology"), less the top folder every file shares: that one is
    the vault or the export itself, never a place in it (L-general-4632)."""
    tops = {name.split("/", 1)[0] for name in names if "/" in name}
    shared = len(tops) == 1 and all("/" in name for name in names)
    return {name: "/".join(name.split("/")[1 if shared else 0 : -1]) for name in names}


#: And what a folder that only holds files is called for being that: a category "pictures" with no note in it says nothing.
_HOLDS_FILES = frozenset({
    "attachments", "attachment", "assets", "files", "images", "image", "img", "pictures", "photos", "media", "resources", "_resources", "static", "uploads",
})


def kept_folder(folder: str | None, *, of_file: bool = False) -> str:
    """The folder name that is worth filing under, or "". A folder in a folder keeps its family, as `Uni/Biology`;
    one that says nothing is passed over, and the outermost go first when the whole does not fit in a name."""
    steps = [" ".join(step.split()) for step in (folder or "").split("/")]
    steps = [step for step in steps if step.lower() not in _SAYS_NOTHING and not (of_file and step.lower() in _HOLDS_FILES) and any(c.isalpha() for c in step)]
    while len(steps) > 1 and len("/".join(steps)) > CATEGORY_NAME_MAX:
        steps.pop(0)
    return "/".join(steps)
