"""Confirm and Not right on every insight line (CHAT_PLAN decision 60, Brief
67): a confirmed insight answers the matching question as a fact the person
vouched for in the next turn; a dismissed one, and its near-variants, stay
away over twenty runs, in chat and in the Patterns line."""

from __future__ import annotations

import json
from datetime import timedelta
import pytest

from sqlalchemy import select

from tessellate.ai import composer, done_jobs, insight_done, insights
from tessellate.core.config import user_now
from tessellate.core.database import DerivedFact, Entry
from tessellate.core import deps
from tessellate.entry import manager
from tests.test_composer_route_688 import _ask
from tests.test_insights import GOLF, TODAY
from tests._app_js import with_pieces
from tests._clock import SUITE_NOW, pin_clock
from tests._app_js import frontend_text


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)

RUNS = 20


def test_key_makes_near_variants_one_insight():
    four = insights.recurrence("golf", GOLF, TODAY)
    three = insights.recurrence("golf", GOLF[1:], TODAY + timedelta(days=1)) or four
    assert insights.key(four) == insights.key(three) == "recurrence:golf"


def test_a_confirmed_insight_is_said_as_the_persons_word_never_hedged():
    found = insights.recurrence("golf", GOLF, TODAY)
    line = insights.confirmed_line(insights._said(found), TODAY)
    known = insights.Memory(confirmed={insights.key(found): {"line": line}})
    for question in ("tell me about golf", "any patterns in my golf notes"):
        result = composer.compose(question, GOLF, today=TODAY, learned=known)
        assert result["parts"][0] == ("confirmed", line), question
        assert "may be" not in result["text"] and "keeps coming up" not in result["text"], question
    #: Said as a person says it (INBOX 1483), never "(confirmed by you, 6 October)".
    assert line == "Golf is a hobby of yours, as you told me on 6 October."


def test_a_dismissed_insight_is_not_said_in_twenty_turns():
    found = insights.recurrence("golf", GOLF, TODAY)
    known = insights.Memory(dismissed=frozenset({insights.key(found)}))
    for turn in range(1, RUNS + 1):
        result = composer.compose("tell me about golf", GOLF, today=TODAY, learned=known, salt="d", turn=turn)
        assert not result["insights"] and "hobby forming" not in result["text"], turn
    shown = composer.compose("tell me about golf", GOLF, today=TODAY)
    assert shown["insights"] and shown["insights"][0]["key"] == "recurrence:golf"


def _golf_notebook(session) -> list[int]:
    """Four golf notes over four weeks, tagged, so the Patterns line fires."""
    now = user_now(deps.get_config()).replace(tzinfo=None)
    ids = []
    for weeks, content in enumerate(("# Golf\n\nGolf after work, a good round.", "# Golf two\n\nGolf range session after work.",
                                     "# Golf three\n\nGolf after work again.", "# Golf four\n\nGolf on Sunday.")):
        entry = manager.create_entry(session, content, tags=["golf"])
        entry.created_at = now - timedelta(days=7 * (3 - weeks) + 1)
        ids.append(entry.id)
    session.commit()
    return ids


def _golf(client) -> dict | None:
    return next((p for p in client.get("/insights/patterns").json()["patterns"] if p["key"] == "recurrence:golf"), None)


def test_confirm_on_the_route_answers_the_next_turn_as_a_fact(client, session):
    _golf_notebook(session)
    pattern = _golf(client)
    assert pattern and not pattern["confirmed"]
    done = client.post("/insights/confirm", json=pattern)
    assert done.status_code == 201
    line = done.json()["line"]
    assert line.startswith("Golf is a hobby of yours, as you told me on ")
    row = session.scalars(select(DerivedFact).where(DerivedFact.kind == "confirmed")).one()
    #: The person's own sentence, not an edit of the measurement: the measurement is the
    #: payload's, so Reset (only for a row edited later) puts this sentence back.
    assert row.model == "you" and not row.edited_by_user and row.original_text is None
    assert json.loads(row.payload)["measured"] == pattern["text"]
    #: The Patterns line now says it as confirmed, with no buttons.
    again = _golf(client)
    assert again["confirmed"] and again["text"] == line
    #: The next chat turn answers the matching question with it, first.
    out = _ask(client, "tell me about golf", use_tools=False)
    assert out["text"].startswith(line), out["text"][:200]


def test_confirming_twice_keeps_one_confirmed_row(client, session):
    """Two Confirms on one pattern (a double press, the line drawn twice) are one fact."""
    _golf_notebook(session)
    pattern = _golf(client)
    first = client.post("/insights/confirm", json=pattern).json()
    second = client.post("/insights/confirm", json=pattern).json()
    assert second["id"] == first["id"] and second["line"] == first["line"]
    assert len(client.get("/learned?kind=confirmed").json()["items"]) == 1


def test_reset_on_an_edited_confirmed_row_puts_the_sentence_back(client, session):
    """Settings, What it learned: Edit then Reset on a confirmed pattern is the
    sentence it was confirmed as, never the raw measurement it came from."""
    _golf_notebook(session)
    pattern = _golf(client)
    done = client.post("/insights/confirm", json=pattern).json()
    listed = client.get("/learned?kind=confirmed").json()["items"][0]
    assert not listed["edited_by_user"]
    client.patch(f"/learned/{done['id']}", json={"text": "Golf is my weekend thing."})
    back = client.post(f"/learned/{done['id']}/reset").json()
    assert back["text"] == done["line"] != pattern["text"]


def test_not_right_on_the_route_keeps_it_and_its_variants_away(client, session):
    ids = _golf_notebook(session)
    pattern = _golf(client)
    dismissed = client.post("/insights/dismiss", json=pattern)
    assert dismissed.status_code == 201
    #: A fifth golf note: the count and the dates change, the insight does not.
    manager.create_entry(session, "# Golf five\n\nGolf after work, best round yet.", tags=["golf"])
    session.commit()
    assert session.get(Entry, ids[0])
    for turn in range(RUNS):
        assert _golf(client) is None, turn
        out = _ask(client, "tell me about golf", use_tools=False)
        said = [i for e in out.get("grounding", []) for i in e.get("insights", [])]
        assert not said and "hobby forming" not in out["text"], turn


def test_a_verdict_with_nothing_to_vouch_for_is_refused(client):
    nothing = client.post("/insights/confirm", json={"rule": "recurrence", "text": "x", "note_ids": []})
    no_rule = client.post("/insights/dismiss", json={"rule": "", "text": "x"})
    assert nothing.status_code == no_rule.status_code == 422


def test_the_route_says_the_insight_and_sends_it_for_its_buttons(client, session):
    """The route's notes carry their day as `written`, not `created_at`: the
    pattern line fired in the evals and never in Chat until the composer
    handed the day over."""
    _golf_notebook(session)
    out = _ask(client, "tell me about golf", use_tools=False)
    said = [i for e in out.get("grounding", []) for i in e.get("insights", [])]
    assert [i["key"] for i in said] == ["recurrence:golf"]
    assert "hobby forming" in out["text"]


# --- Done on a plan line (INBOX 1412) ------------------------------------------------------

PLAN = [
    {"id": 1, "content": "# Study\n\nI plan to lock-in for my assignments this term.", "created_at": "2026-09-01", "tags": []},
]


def _drift_row(session):
    session.add(Entry(id=1, content=PLAN[0]["content"]))
    session.flush()
    found = insights.drift(PLAN, TODAY)
    assert found
    return found[0]


def test_done_removes_the_confirmed_fact_and_hides_the_plan(session):
    row = _drift_row(session)
    body = {"rule": row.rule, "text": row.text, "note_ids": row.note_ids, "slots": row.slots}
    insights.confirm(session, body, TODAY)
    session.flush()
    assert insights.key(row) in insights.memory(session).confirmed
    assert insight_done.done(session, body)["said"] == "Marked done"
    session.flush()
    #: Done is a mark on the job in its note now, which every answer reads, not a wording hidden from the insights
    #: alone (L-general-8403).
    assert insights.key(row) not in insights.memory(session).confirmed
    assert done_jobs.Marked(session).quotes(1, PLAN[0]["content"]) == ["I plan to lock-in for my assignments this term."]
    assert insights.drift([{**PLAN[0], "finished": ["I plan to lock-in for my assignments this term."]}], TODAY) == []


def test_done_on_a_plan_whose_words_are_gone_is_still_not_shown_again(session):
    row = {"rule": "drift", "text": "x", "note_ids": [7], "slots": {"plan": "learn the ukulele"}}
    insight_done.done(session, row)
    assert "drift:learn the ukulele" in insights.memory(session).dismissed


def test_done_is_for_plans_only(session):
    import pytest

    with pytest.raises(ValueError):
        insight_done.done(session, {"rule": "recurrence", "text": "x", "note_ids": [1], "slots": {}})


def test_a_later_note_retires_a_confirmed_drift_fact(session):
    row = _drift_row(session)
    body = {"rule": row.rule, "text": row.text, "note_ids": row.note_ids, "slots": row.slots}
    insights.confirm(session, body, TODAY)
    session.flush()
    assert insights.retire_followed(session, PLAN, TODAY) == 0
    later = [*PLAN, {"id": 2, "content": "Finished: I did lock-in for my assignments.", "created_at": "2026-10-10", "tags": []}]
    assert insights.retire_followed(session, later, TODAY) == 1
    session.flush()
    assert insights.key(row) not in insights.memory(session).confirmed


# --- Done in the browser (INBOX 1412, driven on :8796, 2026-10-27) --------------------------


def _js(name: str) -> str:

    return with_pieces(name)


def test_chat_shows_the_insight_rows_a_digest_answer_hid():
    """A digest answer hides its grounding holder (`renderAnswerGrounding`), and
    the rows were appended into it: Confirm, Not right and Done were in the DOM
    at 0x0 (measured: `.answer-grounding.hidden` held all three buttons)."""
    chat = _js("chat-attach.js")
    after = chat[chat.index("groundingHolder.appendChild(line);") :][:400]
    assert 'groundingHolder.classList.remove("hidden")' in after


def test_a_plan_confirmed_in_place_keeps_its_done():
    """Confirm replaced the row's words and dropped the pair; only a reload
    brought Done back (measured in Tidy: buttons [] after Confirm, ["Done"]
    after reload)."""
    status = frontend_text("status.js")
    line = status[status.index("function insightLine(") :][:1100]
    assert 'verdict === "confirm" && about.rule === "drift"' in line
    assert "attach({ ...about, confirmed: true, confirmed_id: result.id })" in line
