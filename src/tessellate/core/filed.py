"""What a person files a thing under: tags, a category and properties, as a note has.

One mixin on every table of things that are not notes (documents, uploads, a note's files and
recordings), so the Library, the search, the tag counts and the selection bars read the same three
columns whichever table a thing is in (WORLD_CLASS_PLAN decision 65, L-general-4609). Tags are a JSON
string array, properties a JSON object of name to text; "[]", null and "{}" are what an older row
reads. Both lists are sealed with their row, as a private note's tags are.

`Filed.__subclasses__()` is the list of those tables, for the code that has to go through them all.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from tessellate.core.database_base import SealedText

#: The columns that say something, so are sealed with a private row (`_SEALED_COLUMNS`).
SEALED = ("tags", "properties")


class Filed:
    tags: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]", server_default=sql_text("'[]'"))
    properties: Mapped[str] = mapped_column(SealedText(locked="{}"), default="{}", server_default=sql_text("'{}'"))

    @declared_attr
    @classmethod
    def category_id(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("categories.id"), default=None)
