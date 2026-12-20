"""The detail fields a reminder body carries (L-general-750, 751), shared by create and edit."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Importance = Literal["normal", "important", "critical"]
People = Annotated[list[Annotated[str, Field(max_length=80)]], Field(max_length=20)]


class DetailIn(BaseModel):
    """On create: empty and normal unless said."""

    description: str = Field(default="", max_length=2000)
    location: str = Field(default="", max_length=200)
    people: People = []
    importance: Importance = "normal"


class DetailEdit(BaseModel):
    """On edit: only what is sent changes, and an empty field clears it."""

    description: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=200)
    people: People | None = None
    importance: Importance | None = None
