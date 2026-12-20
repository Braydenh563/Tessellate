"""The model's late answer for a note filed by meaning meanwhile, and the note's wait for it (out of
`filing_background`, so `filing_retry` can apply an answer without importing it)."""

from __future__ import annotations

import logging
import threading

from sqlalchemy import select

from tessellate.ai import janitor, lexical_filing, model_category
from tessellate.core import deps
from tessellate.core.database import Category, Entry, impersonate_workspace
from tessellate.entry import manager, manager_text

logger = logging.getLogger("tessellate.api.entries")


class LateFiling:
    """**The model's answer wins, even when it is slow.** Filing gives the
    model `janitor.FILING_MODEL_DEADLINE_SECONDS` so a note never looks stuck;
    past that the note is filed by meaning (a stand-in) and the model keeps
    going on its own thread. When its answer lands it replaces the stand-in,
    unless the note was moved by hand or deleted in the meantime: the owner's
    words, "there's no point in having the app if the notes arent filed
    accurately". Either order is handled: an answer that lands before the
    stand-in is decided is taken instead of it."""

    def __init__(self, entry_id: int, workspace_id: str, content: str = "") -> None:
        self.entry_id = entry_id
        self.workspace_id = workspace_id
        self._content = content
        self._lock = threading.Lock()
        self._stand_in: str | None = None
        self._early: tuple[str, int] | None = None
        #: Set by the janitor when the model misses the wait: the note is
        #: then saved as a stand-in (`manager.STAND_IN`) for its answer.
        self.is_waiting = False
        #: Set when the model was never asked (stalled or busy): the note stands
        #: in and `filing_retry` asks again when the model frees up (L-general-871).
        self.is_deferred = False

    def deferred(self) -> None:
        self.is_waiting = self.is_deferred = True

    def waiting(self) -> None:
        self.is_waiting = True

    def stand_in(self, category: str, confidence: int, filed_by: str) -> tuple[str, int, str]:
        with self._lock:
            if self._early is not None:
                return self._early[0], self._early[1], "llm"
            self._stand_in = category
            return category, confidence, filed_by

    def _calibrated(self, category: str, raw: int) -> int:
        """The model's late number, calibrated as `janitor._ask_llm` does for
        an answer inside the wait (`filing_certainty`). On this thread's own
        session: the late answer has none of the request's."""
        from tessellate.ai import filing_certainty

        try:
            with deps.get_db().session() as session:
                with impersonate_workspace(session, self.workspace_id):
                    entry = session.get(Entry, self.entry_id)
                    if entry is not None:
                        return filing_certainty.calibrated(
                            session, manager_text.readable_content(entry), category, raw, "llm",
                            exclude_entry_id=entry.id,
                        )
        except Exception:
            logger.debug("couldn't calibrate the late answer for entry %s", self.entry_id, exc_info=True)
        return filing_certainty.calibrate(
            raw, "llm", support=None, category_notes=filing_certainty.ESTABLISHED_NOTES
        )

    def _known_or_propose(self, category: str) -> str | None:
        """The notebook's own spelling of the model's late category, or None
        (junk, "Uncategorised", or a new name, which is kept as the note's chip)."""
        try:
            with deps.get_db().session() as session:
                with impersonate_workspace(session, self.workspace_id):
                    existing = [n for n in session.scalars(select(Category.name)) if n != manager.UNCATEGORISED]
            known, proposed = model_category.known_category(existing, category)
        except Exception:
            logger.debug("couldn't check the late category for entry %s", self.entry_id, exc_info=True)
            return None
        if known is None and proposed is not None:
            try:
                with deps.get_db().session() as session:
                    model_category.remember_proposal(session, self.entry_id, proposed)
                    session.commit()
            except Exception:
                logger.debug("couldn't keep the late proposal for entry %s", self.entry_id, exc_info=True)
        return known

    def arrived(self, category: str, confidence: int) -> None:

        if lexical_filing.holds_sensitive(self._content, category):
            return  # decision 6: the model's late answer is held like an early one
        category = self._known_or_propose(category)
        if category is None:
            return  # a name the notebook lacks is a chip, never a write (L-general-600)
        confidence = self._calibrated(category, confidence)
        if lexical_filing.is_unsure(confidence):
            return  # ask when unsure: a late pick under the line waits like an early one
        with self._lock:
            if self._stand_in is None:
                self._early = (category, confidence)
                return
            stand_in = self._stand_in
        self.apply(category, confidence, stand_in)

    def apply(self, category: str, confidence: int, stand_in: str) -> None:

        try:
            with deps.get_db().session() as session:
                with impersonate_workspace(session, self.workspace_id):
                    entry = session.get(Entry, self.entry_id)
                    if entry is None or getattr(entry, "is_deleted", False):
                        return
                    if getattr(entry, "user_filed", False):
                        return
                    # Stopped by hand, or already settled: nothing to replace.
                    if (getattr(entry, "filing_state", "") or "") != manager.STAND_IN:
                        return
                    if manager.category_name_for(session, entry) != stand_in:
                        return  # moved by hand: the person's choice stands
                    manager.record_filing(
                        session,
                        entry,
                        category,
                        by=janitor.filed_by_label("llm", confidence, deps.get_model_manager()),
                    )
                    entry.ai_confidence = confidence
                    entry.filing_state = manager.AUTO_FILED
                    session.commit()
                    logger.info("janitor: late model answer refiled entry %s", self.entry_id)
        except Exception:
            logger.warning("couldn't apply the late filing for entry %s", self.entry_id, exc_info=True)
