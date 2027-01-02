"""Source text: the palette wiring (`paletteUtilityAnswer`) is checked as written in app-palette.js; the answers themselves run for real.

Utilities row 1 (UI_MODERNISATION): one module answers the palette and the chat.

The palette's first row and the chat's `calculate` tool both read
`/utilities/work` (`ai/tools/tool_read._calculate`, over `ai/utilities.answer`
and `ai/arithmetic`), so a phrase answered in one is answered in the other. The
bar is a 40-phrase set at 40 of 40 (measured before: 34 of 40 through
`utilities.answer` alone; "sqrt 144", "100/7", "18% tip on 64", "half of 90",
"date in 30 days" and "25% off 80" found nothing).
"""

from __future__ import annotations

from pathlib import Path

from datetime import datetime, timezone

import pytest

import tests._seed_r9_1109 as sd
from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests._consent import confirmed

#: Each phrase with a piece its answer must hold (dates are read on the fixed clock).
PHRASES = {
    "15% of 240": "36", "5 km in miles": "3.1", "days until 25 Dec": "day", "3pm Tokyo in London": "London",
    "20% of 85": "17", "12 inches in cm": "30.48", "100 f in c": "37.7", "2 lb in kg": "0.9",
    "3 miles in km": "4.8", "10 kg in pounds": "22", "days until christmas": "day",
    "how many days until 1 jan": "day", "weeks until 1 march": "week", "9am London in New York": "New York",
    "5pm New York in Tokyo": "Tokyo", "noon Paris in Sydney": "Sydney", "what time is it in Tokyo": "Tokyo",
    "sqrt 144": "12", "2^10": "1,024", "12*7": "84", "(4+5)*3": "27", "100/7": "14.2",
    "18% tip on 64": "11.52", "15 percent of 300": "45", "convert 30 c to f": "86", "1 gallon in litres": "3.79",
    "500 ml in cups": "2.11", "1 mile in metres": "1,609", "60 mph in km/h": "96.56", "10 usd in eur": "EUR",
    "what is 7 times 8": "56", "half of 90": "45", "average of 3, 5, 10": "6", "sum of 4, 8, 15": "27",
    "date in 30 days": "202", "what day is 25 december": "Friday", "days between 1 jan and 1 mar": "59",
    "2 hours in minutes": "120", "1 tb in gb": "1,000", "25% off 80": "60",
}

#: A day the set holds on: Christmas still ahead, and "1 jan" and "1 mar" (each read as its nearest) in one year.
DECEMBER = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def test_the_set_is_forty():
    assert len(PHRASES) == 40


@pytest.mark.parametrize("phrase", list(PHRASES))
def test_each_phrase_is_answered_through_the_one_module(ai_client, monkeypatch, phrase):
    #: On the real clock "what day is 25 december" turned to next year's (a Saturday) the day after Christmas,
    #: which is the answer the app means: it names "the next one from today".
    pin_clock(monkeypatch, DECEMBER)
    got = ai_client.get("/utilities/work", params={"q": phrase}).json()
    assert "error" not in got, got
    assert PHRASES[phrase] in got["answer"], got


#: Dates where each end, or the verb, was read alone (L-chat-3666): (asked on, phrase, what the answer holds).
READ_TOGETHER = [
    ("2026-12-26", "what day was 25 december", "25 December 2026 was a Friday"),
    ("2026-12-26", "what day was christmas", "the last one up to today"),
    ("2026-12-26", "what day is 25 december", "25 December 2027 is a Saturday"),
    ("2026-12-26", "what day is 3 march 1990", "3 March 1990 was a Saturday"),
    ("2026-08-10", "days between 1 jan and 1 mar", "1 January 2027 to Monday 1 March 2027 is 59 days"),
    ("2026-08-10", "days between 28 dec and 3 jan", "is 6 days"),
    ("2026-08-10", "days between today and 1 mar", "1 March 2027 is 203 days"),
    ("2026-08-10", "days from 25 dec to today", "25 December 2025 to Monday 10 August 2026 is 228 days"),
    ("2026-08-10", "days between 1 jan 2024 and 1 mar", "1 March 2024 is 60 days"),
    ("2026-08-10", "days between 1 jan and 1 mar 2026", "1 January 2026 to Sunday 1 March 2026 is 59 days"),
    ("2026-08-10", "days between monday and friday", "Friday 14 August 2026 is 4 days"),
    ("2026-08-10", "weeks from 1 jan to 1 mar", "is 8 weeks and 3 days"),
    ("2026-08-10", "days between 1 mar 2026 and 1 jan 2026", "is 59 days"),
]


@pytest.mark.parametrize(("on", "phrase", "holds"), READ_TOGETHER)
def test_the_two_ends_and_the_verb_are_read_together(on, phrase, holds):
    from tessellate.ai import utilities

    said = "".join(text for _kind, text in utilities.answer(phrase, datetime.fromisoformat(f"{on}T12:00:00+00:00")))
    assert holds in said, said


@pytest.fixture
def chat(client, session, monkeypatch):
    sd.seed(session)
    go = sd.asker(client, monkeypatch, chat=True)

    def run(question):
        text, events = go(question)
        done = confirmed(client, list(events))
        return "".join(e.get("delta", "") for e in done if e.get("type") == "answer") if done != events else text

    return run


@pytest.mark.parametrize("phrase", list(PHRASES))
def test_the_chat_answers_each_phrase_the_same_with_no_model(chat, phrase):
    assert PHRASES[phrase] in chat(phrase)


ROOT = Path(__file__).resolve().parents[1]
PALETTE = frontend_text("app-palette.js")


def _block(name: str) -> str:
    start = PALETTE.index(f"function {name}")
    return PALETTE[start : start + 2400]


def test_the_palette_reads_the_same_route_and_puts_the_answer_first():
    rows = _block("utilityPaletteRows")
    assert rows.index("paletteUtilityAnswer(lowered)") < rows.index("PALETTE_TIMER")
    answer = _block("paletteUtilityAnswer")
    assert "/utilities/work?q=" in answer
    #: Enter copies: the row's run copies the answer, said once.
    assert "copyToClipboard(" in answer and 'toast(voiceLine("done", "Copied the answer"))' in answer
    #: The answer arrives after the keystroke: the box redraws only while the words are the same.
    assert "finderState.refresh?.()" in answer


def test_the_palette_asks_only_for_words_that_can_be_worked_out():
    answer = _block("paletteUtilityAnswer")
    assert "PALETTE_WORKABLE.test(" in answer
    assert "const PALETTE_WORKABLE" in PALETTE


def test_typing_asks_once_the_words_settle_and_keeps_the_last_answer_meanwhile():
    """ux-auditor 2026-12-05: "3pm Tokyo in London" sent 16 requests, one a key, and the Answer header
    flipped five times in 0.2 s (a 28 px jump of every row under it) while each prefix was in flight."""
    answer = _block("paletteUtilityAnswer")
    assert "setTimeout(" in answer and "PALETTE_WORK_WAIT" in PALETTE
    #: While the new words are asked, the last answer holds the row; Enter waits for the new one.
    assert "paletteWorkedLast" in answer


def test_the_answer_row_reads_whole_and_names_itself_once():
    answer = _block("paletteUtilityAnswer")
    #: A clipped answer on a phone (no preview pane there) is read whole from the row's title.
    assert "why:" in answer
    #: The label's own full stop doubled the join comma in the row's aria-label.
    assert 'got.answer.replace(/\\.$/, "")' in answer.split("label:")[1].split("\n")[0]
    #: "Read as" is said only when it differs from the words typed; the preview says Enter.
    assert "Enter copies it." not in answer
    #: The count line says the answer when it arrives (aria-live), not only "2 results".
    assert "Answer: " in (ROOT / "frontend/js/find-box.js").read_text(encoding="utf-8")
