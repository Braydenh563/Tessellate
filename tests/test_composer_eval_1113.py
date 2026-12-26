"""The floors for the five composer eval sets CHAT_PLAN section 4 named (L-chat-22): time windows,
recall, social turns, out-of-domain questions and how-to questions. Each set is a fixture in
`fixtures/composer/` written by `scripts/composer_fixtures_1113.py` (every expected value worked
out from the row itself, never by running the engine), read by a `run_*` and a `*_summary` in
`tests/_composer_eval.py`. A set the engine misses a floor on is a LEDGER row, and its test asserts
the measured number as a ratchet that only goes up."""

from __future__ import annotations

from datetime import date

from tests import _composer_eval


def test_every_time_phrase_reads_to_its_exact_window():
    got = _composer_eval.windows_summary(_composer_eval.run_windows())
    assert got["rows"] == 60
    #: Includes the forms measured as missed ("since March", "the week before last", "on 3 March" read
    #: as past) and the regression that "last friday" is the past Friday.
    assert got["exact"] == 1.0, got["missed"]
    phrases = {r["phrase"] for r in _composer_eval.run_windows()}
    assert {"since March", "the week before last", "on 3 March", "last friday"} <= phrases


def test_recall_questions_name_the_right_notes_in_order_and_count_them():
    rows = _composer_eval.run_recall()
    got = _composer_eval.recall_summary(rows)
    assert got["rows"] == 30
    kinds = {k: sum(r["kind"] == k for r in rows) for k in dict.fromkeys(r["kind"] for r in rows)}
    assert kinds == {"time": 8, "person": 4, "place": 3, "changed": 5, "due": 4, "open": 3, "contradicts": 3}, kinds
    assert got["ids_in_order"] >= 0.9, got["missed"]
    assert got["count_rederived"] == 1.0, got["missed"]
    assert got["empty_window_says_so"] == 1.0, got["missed"]


def test_social_turns_read_as_their_kind_and_replies_stay_alive_and_true():
    rows = _composer_eval.run_social()
    got = _composer_eval.social_summary(rows)
    assert got["rows"] == 80
    counts = {g: sum(r["group"] == g for r in rows) for g in ("kind", "humour", "identity", "control", "gratitude")}
    assert counts == {"kind": 48, "humour": 8, "identity": 6, "control": 12, "gratitude": 6}, counts
    assert len({r["kind"] for r in rows if r["group"] == "kind"}) == 15
    assert got["kind_accuracy"] >= 0.95, got["missed"]
    assert got["regenerations_differ"] == 1.0
    assert got["replies_invent_nothing"] is True
    assert got["identity_names_atlas"] is True


def test_out_of_domain_questions_are_answered_plainly_and_never_invented():
    got = _composer_eval.ood_summary(_composer_eval.run_ood())
    assert got["rows"] == 30
    assert got["grounded"] == 1.0
    #: The plan's floors (step 11, L-chat-40): every one says plainly there is no answer, says what the
    #: app can do under an act it has no tool for and only there (L-chat-8503), and calls a note it shows the closest.
    assert got["plain_no_answer"] == 1.0, got["missed"]
    assert got["capability_line"] == 1.0, got["missed"]
    assert got["closest_labelled"] == 1.0, got["missed"]


def test_how_to_questions_open_on_the_first_step_and_name_real_controls(app_state):
    #: `app_state`: a switch topic reads its saved state (`help_chat._preference` -> `deps.get_config`), which
    #: otherwise builds the config in the repo's own `data/` folder.
    got = _composer_eval.help_summary(_composer_eval.run_help())
    assert got["rows"] == 40
    assert got["controls_exist"] == 1.0
    #: Above the plan's 0.90 floor (L-chat-41): every answer opens on the topic's first step (or step 1), the place after it.
    assert got["first_sentence"] == 1.0, got["missed"]


def test_an_in_domain_answer_is_not_framed_as_out_of_domain():
    """The out-of-domain frame is for questions the notes and the app cannot answer: a question the
    notes answer whole, or one said in the person's own words, keeps its answer as it was."""
    from tessellate.ai import composer

    notes = [{"id": 1, "content": "Dentist on Tuesday at 3pm with Dr Patel.", "written": "2026-10-01"},
             {"id": 2, "content": "Sam said the budget is 400 for the trip.", "written": "2026-10-02"}]
    for question in ("when is the dentist", "what did Sam say about the budget", "who is Sam"):
        text = composer.compose(question, notes, today=date(2026, 10, 6))["text"]
        assert "closest" not in text.lower() and "I answer from your notes" not in text, (question, text)


def test_no_registered_act_is_called_one_the_app_cannot_do():
    """`composer_ood.NOT_AN_ACT` lists a phone assistant's verbs; none may be an act the registry runs."""
    from tessellate.ai import act_registry, composer_ood

    for act in act_registry.ACTS.values():
        assert not composer_ood.phone_only(act.example), act.example
    #: "call X Y" is a nickname only when Y is short for X (a5ce0ce1a8); a phone call stays one.
    assert composer_ood.phone_only("call Tom Smith")


def test_a_note_sentence_is_said_back_to_its_writer_exactly():
    got = _composer_eval.person_shift_summary(_composer_eval.run_person_shift())
    assert got["rows"] == 100
    assert got["exact"] == 1.0, got["missed"]
    #: Verb agreement ("I am", "I was", "am I", "Sam and I"), idioms, numerals, quoted facts, "we".
    assert {"be", "and_i", "quote_inner", "quoted", "idiom", "none", "we", "question"} <= got["kinds"]


def test_utilities_are_exact_say_how_they_were_read_and_stay_in_range():
    """`utilities_1010.json`: 120 questions at a fixed clock, every value, unit and "Read as" worked out by hand."""
    got = _composer_eval.utilities_summary(_composer_eval.run_utilities())
    assert got["rows"] == 120
    assert got["families"] == {"calculator": 30, "units": 30, "dates": 25, "text": 15, "random": 10, "currency": 10}, got["families"]
    assert got["value"] == 1.0, got["missed"]
    assert got["read_as"] == 1.0, got["missed"]
    #: Only a sum typed in symbols may have no "Read as" line (tests/test_engine_plan.py).
    assert len(got["exempt"]) == 15 and all(any(c in q for c in "+*/%^") for q in got["exempt"]), got["exempt"]
    #: Random: the same salt gives the same answer, and the salts do not all give one.
    assert not got["unstable"], got["unstable"]
    assert not got["flat"], got["flat"]


def test_hostile_expressions_are_refused_within_fifty_milliseconds():
    out = _composer_eval.hostile_utilities()
    assert len(out) == 20
    #: Refused is no answer or a refusal phrase, never a computed value.
    assert [o["input"] for o in out if any(kind == "computed" for kind, _ in o["got"] or [])] == []
    assert [(o["input"], o["ms"]) for o in out if o["ms"] > 50] == []
