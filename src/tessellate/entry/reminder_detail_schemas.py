"""The detail fields a reminder body carries (L-general-750, 751; events, TIMELINE_PLAN 12), shared by create and edit."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

Importance = Literal["normal", "important", "critical"]
#: "alarm" is the Clock's: a reminder that rings through quiet hours (`core/ring_times.py`).
Kind = Literal["reminder", "event", "alarm"]
People = Annotated[list[Annotated[str, Field(max_length=80)]], Field(max_length=20)]


class DetailIn(BaseModel):
    """On create: empty and normal unless said."""

    description: str = Field(default="", max_length=2000)
    location: str = Field(default="", max_length=200)
    people: People = []
    importance: Importance = "normal"
    #: A calendar event (TIMELINE_PLAN 12 rows 7 and 8): `due_at` is its start, `end_at` its end.
    kind: Kind = "reminder"
    end_at: datetime | None = None


class DetailEdit(BaseModel):
    """On edit: only what is sent changes, and an empty field clears it."""

    description: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=200)
    people: People | None = None
    importance: Importance | None = None
    kind: Kind | None = None
    #: Null clears the end.
    end_at: datetime | None = None
