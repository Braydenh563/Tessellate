"""The first words of a days' review: what was written and made (L-general-4734)."""

from __future__ import annotations


def review_lead(v, views: list, count_word) -> None:  # noqa: ANN001
    """"You wrote ten notes, and made one board and one map": a board and a map are not notes (L-general-4734)."""
    notes = sum(1 for w in views if w.kind not in ("board", "map"))
    made = [(kind, n) for kind in ("board", "map") if (n := sum(1 for w in views if w.kind == kind))]
    if notes == 1:
        v.t("v_review_lead_one")
    elif notes:
        v.t("v_review_lead").m(count_word(notes)).t("v_review_notes")
    for i, (kind, n) in enumerate(made):
        if not notes and not i:
            v.word("You made ")
        else:
            v.word(", and made " if not i else " and ")
        v.word(f"{count_word(n)} {kind}{'' if n == 1 else 's'}")
