"""The contact book's models (L-general-747): a contact, its interaction log, and the notes an interaction links.

A contact is the stored form of a person the notes already name: `entity_id` points at the person entity, so
the entity page and a mention open the same record, and extraction finding the name again lands on the same
entity. Its words are sealed like a private note's (`SealedText`) when the contact is private or its space is.
Imported by `database` at its end, like `database_models_more`, and by nothing else. It also holds the sealing
registrations of `database_models_more`'s models (that file is at its size cap).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_models_more import Document, DocumentAiEdit, DocumentAskTurn, DocumentRevision, MediaUpload
from tessellate.core.database_base import _OWN_PRIVATE, _SEALED_BY_OWNER, _SEALED_COLUMNS, _SPACE_SEALED, Base, DateTime, PermanentIds, SealedText, SealedTitle, WorkspaceMixin, stamp


class Contact(Base, WorkspaceMixin, PermanentIds):
    """A person kept with their details: name, description, contact details (`details`, a JSON list of
    `{kind, label, value}`, kind phone, email, address or link), free fields (`fields`, a JSON list of
    `{label, value}`). JSON kept as text so the one sealed column type covers it."""

    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: The person entity this contact is the record of; null for a contact no note names and that is
    #: private (a private contact's name is not copied into the entity table, which nothing seals).
    entity_id: Mapped[int | None] = mapped_column(ForeignKey("entities.id", ondelete="SET NULL"), default=None, index=True)
    #: The person entity this contact itself made (its name written to the plain entity table), so sealing takes
    #: back only that one and unsealing links the name again.
    made_entity_id: Mapped[int | None] = mapped_column(Integer, default=None)
    name: Mapped[str] = mapped_column(SealedTitle(200, locked="A private contact"))
    description: Mapped[str] = mapped_column(SealedText(), default="")
    details: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    fields: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    #: "YYYY-MM-DD", or "--MM-DD" with no year (`core/birthday.py`); "" for none.
    birthday: Mapped[str] = mapped_column(SealedText(), default="")
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    #: In the bin since, or None (`entry/kept_bin.py`, L-general-3330); its log and its links stay with it. Additive.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class ContactInteraction(Base):
    """One line of a contact's log: when, and what happened. Sealed with its contact."""

    __tablename__ = "contact_interactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    text: Mapped[str] = mapped_column(SealedText(locked="A private interaction"), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class ContactNote(Base):
    """A note an interaction links. Ids only: a private or binned note is left out of every list
    (`repo/contacts.py`), so sealing the note needs nothing here."""

    __tablename__ = "contact_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    interaction_id: Mapped[int] = mapped_column(ForeignKey("contact_interactions.id", ondelete="CASCADE"), index=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class ContactRelation(Base, PermanentIds):
    """A link between two contacts, set by hand (L-general-6352): `other_id` is `contact_id`'s `kind`, read the other
    way round on the other's page (`repo/contact_relations.py`). Ids and a fixed word, so there is nothing to seal; a
    private or binned contact is left out where it is read. A new table: `create_all` puts it on an old database. A join's Undo names
    rows by id, so an id is never handed out twice (`PermanentIds`)."""

    __tablename__ = "contact_relations"

    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    other_id: Mapped[int] = mapped_column(ForeignKey("contacts.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


# Sealed like a private note's words: a contact while it or its space is private, an interaction as its contact.
_SEALED_COLUMNS.update({Contact: ("name", "description", "details", "fields", "birthday"), ContactInteraction: ("text",)})
_SPACE_SEALED.append(Contact)
_OWN_PRIVATE[Contact] = "is_private"
_SEALED_BY_OWNER[ContactInteraction] = (Contact, "contact_id")

# How `database._sealed_owner_private` finds a row's owner: a picture is private while a private note embeds it,
# a document's revision, AI edit and ask turn are sealed as their document is.
_OWN_PRIVATE[MediaUpload] = "in_private_note"
_SEALED_BY_OWNER.update({cls: (Document, "document_id") for cls in (DocumentRevision, DocumentAiEdit, DocumentAskTurn)})
