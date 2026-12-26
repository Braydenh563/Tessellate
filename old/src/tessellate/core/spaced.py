"""When a reviewed card is due next (L-chat-828): SM-2 in four grades, pure, so every step is testable with numbers.

`again` brings the card back in ten minutes (the same sitting) and costs ease; `hard`, `good` and `easy` stretch the
interval by 1.2, the ease and 1.3 times the ease, the first two good reviews being one day and three. Ease keeps to 1.3..3.0.
"""

from __future__ import annotations

from datetime import datetime, timedelta

GRADES = ("again", "hard", "good", "easy")
MIN_EASE, MAX_EASE, START_EASE = 1.3, 3.0, 2.5
AGAIN_AFTER = timedelta(minutes=10)


def schedule(interval_days: int, ease: float, reps: int, grade: str, now: datetime) -> dict:
    """`{interval_days, ease, reps, lapsed, due}` after one review at `now`."""
    if grade not in GRADES:
        raise ValueError(f"grade is one of {', '.join(GRADES)}")
    if grade == "again":
        return {"interval_days": 0, "ease": max(MIN_EASE, ease - 0.2), "reps": 0, "lapsed": True, "due": now + AGAIN_AFTER}
    if grade == "hard":
        days, ease, reps = max(1, round(interval_days * 1.2)), ease - 0.15, reps + 1
    elif grade == "good":
        days, reps = (1, 1) if reps == 0 else (3, 2) if reps == 1 else (max(1, round(interval_days * ease)), reps + 1)
    else:
        days = 4 if reps == 0 else max(1, round(interval_days * ease * 1.3))
        ease, reps = ease + 0.15, reps + 1
    ease = min(MAX_EASE, max(MIN_EASE, ease))
    return {"interval_days": days, "ease": ease, "reps": reps, "lapsed": False, "due": now + timedelta(days=days)}
