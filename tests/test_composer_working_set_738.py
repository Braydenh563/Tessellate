"""L-chat-738: the last answer's lines are the working set for ordinal, superlative, count, sum and sort follow-ups."""

from __future__ import annotations

from datetime import date

from tests import _ask_set, _owner_asks
from tests._clock import pin_clock
from tessellate.ai import composer_working_set as ws

ANSWER = "You applied to PwC on 3 December, from your Job applications note.\n\n**Also:** You applied to Deloitte on 5 December. KPMG applications close on 15 January."


def test_rows_drop_the_attribution_and_keep_every_line():
    assert ws.rows(ANSWER) == ["You applied to PwC on 3 December.", "You applied to Deloitte on 5 December.", "KPMG applications close on 15 January."]


MISS = ("I couldn't find anything on kites. Do you remember roughly when you wrote it?\n\nSearch by meaning is off, so this read your words only; "
        "turn it on in Settings, Search and index.\n\nThe model stopped before it could answer, so this is Atlas's answer from your notes.")


def test_the_words_on_how_an_answer_was_made_are_no_rows():
    assert ws.rows(MISS) == ["I couldn't find anything on kites.", "Do you remember roughly when you wrote it?"]


def test_the_second_one_after_nothing_found_is_not_the_question_it_asked_back(client):
    text = _ask_set._ask(client, "second one", [{"question": "What did I write about kites?", "answer": MISS}])["text"]
    assert "roughly when" not in text and "The second one:" not in text, text


def test_a_day_reads_in_either_order_and_rolls_to_the_next_year():
    today = date(2026, 12, 21)
    assert ws.when("closes on 15 January", today) == date(2027, 1, 15)
    assert ws.when("due December 5th", today) == date(2026, 12, 5)
    assert ws.when("no day here", today) is None


def _chain(client, session, monkeypatch, *asks):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _owner_asks.NOW)
    for note in _owner_asks.NOTES:
        manager.create_entry(session, note)
    session.commit()
    history, text = [], ""
    for ask in ("what are my job applications", *asks):
        text = _ask_set._ask(client, ask, history[-4:])["text"]
        history.append({"question": ask, "answer": text})
    return text


def test_sort_count_and_ordinal_run_over_the_last_answer(client, session, monkeypatch):
    text = _chain(client, session, monkeypatch, "sort them by date")
    assert text.index("PwC") < text.index("Deloitte") < text.index("KPMG")


def test_how_many_of_them_filters_the_lines(client, session, monkeypatch):
    assert _chain(client, session, monkeypatch, "how many of them are about deloitte").startswith("1 of those 3 lines mentions deloitte")
    assert _chain(client, session, monkeypatch, "the last one").startswith("The last one: KPMG")


# L-chat-1905: a table answer's rows keep kind, id and number columns.
MIXED = ("You have four rows.\n\n| Item | Words | Cost |\n| --- | --- | --- |\n| [Lease](#/docs/1) | 10 words | $320 |\n| [Dentist](#/notes/7) | 3 words | $180 |\n"
         "| [Packing](#/docs/3) | 40 words | $45 |\n| [Wifi](#/notes/9) | 1 word | $12.50 |")


def _table(asked: str) -> str:
    from tessellate.ai import composer_working_table as wt

    return wt.answer(MIXED, asked).text


def test_table_rows_keep_kind_id_and_numbers():
    from tessellate.ai import composer_working_table as wt

    head, rows = wt.table(MIXED)
    assert head == ["Item", "Words", "Cost"]
    assert [(r.label, r.kind) for r in rows] == [("Lease", "document"), ("Dentist", "note"), ("Packing", "document"), ("Wifi", "note")]
    assert rows[0].link == "[Lease](#/docs/1)" and rows[3].nums[2][0] == 12.5


def test_superlatives_pick_the_column_the_ask_names():
    assert _table("which is the longest").startswith("[Packing](#/docs/3) is the longest, 40 words.")
    assert _table("which has the fewest words").startswith("[Wifi](#/notes/9) has the fewest words, 1 word.")
    assert _table("which is the cheapest").startswith("[Wifi](#/notes/9) is the cheapest, $12.50.")
    assert wt_none("which has the most calories")


def wt_none(asked: str) -> bool:
    from tessellate.ai import composer_working_table as wt

    return wt.answer(MIXED, asked) is None


def test_sums_and_averages_run_down_a_column():
    assert _table("how many words in total") == "4 rows add up to 54 words."
    assert _table("total the cost") == "4 rows add up to $557.50."
    assert _table("what is the average") == "The average is 13.5 words across 4 rows."


def test_filter_and_count_by_kind():
    assert _table("only the documents").startswith("2 of the 4 rows are documents.") and "Dentist" not in _table("only the documents")
    assert _table("how many of them are notes") == "2 of the 4 rows are notes."


def test_the_pick_leaves_the_table_as_the_set():
    from tessellate.ai import composer_working_table as wt

    pick = "[Packing](#/docs/3) is the longest, 40 words."
    assert wt.latest([{"question": "list", "answer": MIXED}, {"question": "which", "answer": pick}], pick) == MIXED
    assert wt.latest([], "no table here") == ""


def test_a_documents_table_then_which_is_the_longest(client):
    import json

    for title, body in (("Lease", "a b c d e f"), ("Brief", "a b"), ("Plan", "a b c d e f g h i j")):
        client.post("/documents", json={"title": title, "content": body})

    def ask(q, history):
        with client.stream("POST", "/chat/stream", json={"question": q, "use_tools": False, "history": history}) as r:
            return "".join(e["delta"] for e in (json.loads(line) for line in r.iter_lines() if line.strip()) if e["type"] == "answer")

    listed = ask("list all my documents", [])
    turns = [{"question": "list all my documents", "answer": listed}]
    assert "Plan" in ask("which is the longest", turns).split(" is the longest")[0]
    assert ask("how many words in total", turns) == "18 words in all, across 3 documents."  # the one table reader's words since 2026-12-26 (L-chat-3660)
