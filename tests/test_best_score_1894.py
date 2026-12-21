"""L-chat-1894: "what's my best golf score" says the score a note says was shot, not golf spending; golf's best
is its lowest, any other subject's its highest, and one score is said as the only one."""

from datetime import date

from tessellate.ai import composer_digest


def _ask(question: str, *notes: str) -> str:
    rows = [{"id": i + 1, "content": c, "created_at": f"2026-11-0{i + 1}T10:00:00", "category": "", "tags": []} for i, c in enumerate(notes)]
    return composer_digest.answer(question, rows, today=date(2026, 11, 10))["text"]


GOLF = ("# Golf\n\nPlayed Northbridge on 1 November and shot 98. Played Moore Park on 8 November and shot 91.",
        "# Golf spending\n\nSpent 240 on golf this year: 180 on clubs and 60 on balls.")


def test_the_best_golf_score_is_the_lowest_and_leads():
    said = _ask("what's my best golf score", *GOLF)
    assert said.startswith("Your best golf score is 91"), said
    assert "240" not in said.split("\n")[0], said


def test_the_worst_golf_score_is_the_highest():
    assert _ask("what was my worst golf score", *GOLF).startswith("Your worst golf score is 98"), _ask("what was my worst golf score", *GOLF)


def test_a_quiz_score_best_is_the_highest():
    said = _ask("what's my best quiz score", "# Quizzes\n\nScored 14 on quiz 1. Got 18 on quiz 2.")
    assert said.startswith("Your best quiz score is 18"), said


def test_one_score_is_said_as_the_only_one():
    said = _ask("what's my best golf score", GOLF[0].split(" Played Moore")[0], GOLF[1])
    assert said.startswith("The only golf score in your notes is 98"), said
