"""A typed question in the audit log is kept only sealed (L-general-637, owner 2026-12-20).

`queried` rows (and the `forgot` row that names one) hold the person's own words.
They go in sealed with the vault key; Ask again and Activity read them while it is
open. With no key (no vault set up) nothing is kept in the clear: the placeholder
is stored, which is also what a locked read shows (`AuditLog.detail`'s `locked`).
"""

from __future__ import annotations

QUESTION_ACTIONS = frozenset({"queried", "forgot"})
QUESTION_HIDDEN = "question hidden"


def of(action: str, detail):  # noqa: ANN001, ANN201
    """`detail` as the log may store it for this action."""
    if action not in QUESTION_ACTIONS or not detail:
        return detail
    from tessellate.core.database_base import LinkReason, SealMe

    return SealMe(detail) if LinkReason.key_source() is not None else QUESTION_HIDDEN
