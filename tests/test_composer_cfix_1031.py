"""The composer audit of 2026-10-31 (docs/roadmap/agent-remaining/audit-1031-composer.md),
one class per test group, each over many phrasings. Notebook and fixed clock:
`tests/_seed_1031c.py` (Saturday 31 October 2026, 11:30)."""

from __future__ import annotations

import re

import pytest

import tests._seed_1031c as seed_c
from tessellate.ai import cite_marks
from tests._consent import confirmed

@pytest.fixture(autouse=True)
def _a_fixed_day(monkeypatch):
    """The reply's seed carries the day (`chat_said._reply_seed`), so the phrasing picked for "ticked off" moved with
    the real calendar: on 2026-11-05 it became "Done. Ticked off ...". Tests use a fixed clock (CLAUDE.md section 8)."""
    import datetime as _dt

    from tessellate.core import clock

    monkeypatch.setattr(clock, "today", lambda: _dt.date(2026, 11, 4))



@pytest.fixture
def notebook(client, session, monkeypatch):
    seed_c.seed(session)
    return seed_c.asker(client, monkeypatch)


@pytest.fixture
def big_notebook(client, session, monkeypatch):
    seed_c.seed(session, filler=150)
    return seed_c.asker(client, monkeypatch)


# C1. A note titled with the name is a member of "who is X", whatever its body says.

@pytest.mark.parametrize("question", [
    "who is Tom", "who's Tom", "tell me about Tom", "what do I know about Tom", "what have I written about Tom",
    "what do my notes say about Tom", "who is tom?", "WHO IS TOM",
])
def test_the_note_titled_with_the_name_is_said_for_a_who_ask(notebook, question):
    said, _ = notebook(question)
    assert "data team at Vireo" in said, said
    #: Intent unchanged (all three notes on Tom are told); "in three notes" went with the stock lines (L-chat-8503).
    assert "coffee beans" in said and "draft the API spec" in said, said


@pytest.mark.parametrize("question", ["where does Tom work", "what does Tom do", "what does Tom do for work", "where does Tom work again"])
def test_a_pronoun_line_in_the_note_titled_with_the_name_answers_a_slot(notebook, question):
    said, _ = notebook(question)
    assert "data team at Vireo" in said, said


# C2. A list item is not a newer value of a relation.

@pytest.mark.parametrize("question", [
    "who is Sara", "what have I written about Sara", "what is in the Sara note", "what does Sara want for her birthday",
    "what should I get Sara", "tell me about Sara", "when is Sara's birthday",
])
def test_a_gift_list_does_not_replace_the_sara_note(notebook, question):
    said, _ = notebook(question)
    assert "used to be" not in said and "my sister" not in said, said
    assert "an older note" not in said.lower() and "earlier, on" not in said.lower(), said


def test_a_real_replacement_is_still_reported_in_the_second_person():
    from tessellate.ai import supersede

    notes = [
        {"content": "Uni days this semester: Tuesday and Thursday", "created_at": "2026-02-20T10:00:00"},
        {"content": "Uni days this semester are Monday and Wednesday", "created_at": "2026-07-20T10:00:00"},
    ]
    kept, replaced = supersede.current("what are my uni days", notes)
    assert len(kept) == 1 and replaced
    first_person = [{"content": "My favourite colour is blue", "created_at": "2026-01-01"}, {"content": "My favourite colour is now green", "created_at": "2026-06-01"}]
    kept, replaced = supersede.current("what is my favourite colour", first_person)
    assert len(kept) == 1
    assert "your" not in supersede.older_line(replaced) or "my" not in supersede.older_line(replaced)


@pytest.mark.parametrize("old, new", [("Sara is my sister", "Sara: a jazz record"), ("Tom is my brother", "Tom: coffee beans"), ("Sara is my sister", "Sara is a runner")])
def test_a_relation_is_never_a_stale_value(old, new):
    from tessellate.ai import supersede

    notes = [{"content": old, "created_at": "2026-01-01"}, {"content": new, "created_at": "2026-06-01"}]
    kept, replaced = supersede.current("who is " + old.split()[0], notes)
    assert len(kept) == 2 and not replaced


# C3. A holiday or month word in a topic question is searched for, not read as a day of writing.

@pytest.mark.parametrize("question", [
    "what do I know about Christmas", "tell me about Christmas", "anything about Christmas", "what have I written about Christmas",
    "what do I know about christmas", "who is coming for Christmas", "who's coming for Christmas", "what do my notes say about Christmas",
])
def test_a_holiday_in_a_topic_question_finds_the_notes_that_hold_it(notebook, question):
    said, _ = notebook(question)
    assert "coming for Christmas" in said, said
    assert "Nothing went" not in said and "can't find" not in said and "couldn't find" not in said, said


@pytest.mark.parametrize("question", ["how much did I save in October", "how much have I saved in October", "how much did I save in October?"])
def test_a_verb_and_a_month_read_the_months_notes_that_hold_the_verb(big_notebook, question):
    said, _ = big_notebook(question)
    assert "$500" in said and "can't find" not in said, said


@pytest.mark.parametrize("phrase, said", [
    ("Christmas", "at Christmas"), ("christmas", "at Christmas"), ("Easter", "at Easter"), ("the weekend", "over the weekend"),
    ("in October", "in October"), ("last week", "last week"), ("20 October", "on 20 October"), ("Halloween", "on Halloween"),
])
def test_a_time_phrase_carries_its_preposition(phrase, said):
    from tessellate.ai import composer

    assert composer.window_said(phrase) == said


@pytest.mark.parametrize("question, kept", [
    ("what did I write in October", True), ("what did I write last week", True), ("what did I do at Christmas", True),
    ("what do I know about last week", True), ("what do I know about Christmas", False), ("who is coming for Christmas", False),
    ("what do I know about the weekend", False), ("what do I know about October", False),
])
def test_only_a_writing_question_keeps_the_window(question, kept):
    import datetime as _dt

    from tessellate.ai import composer

    assert bool(composer.plan(question, _dt.date(2026, 10, 31)).window) is kept


def test_the_search_does_not_read_a_topic_holiday_as_a_range():
    import datetime as _dt

    from tessellate.search import query

    for question in ("who is coming for Christmas", "what do I know about Christmas", "tell me about Easter"):
        understood = query.understand(question, _dt.date(2026, 10, 31))
        assert not understood.has_range and understood.subject, question
    assert query.understand("what did I do at Christmas", _dt.date(2026, 10, 31)).has_range


# C12. A follow-on keeps its subject: a pronoun, a person, a total, "the last one".

@pytest.mark.parametrize("question, previous, said", [
    ("how much does it cost", "tell me about the Lisbon trip", "how much does the Lisbon trip cost"),
    ("when is it", "tell me about the Lisbon trip", "when is Lisbon trip"),
    ("what should I get her", "who is Sara", "what should I get Sara"),
    ("when is her birthday", "who is Sara", "when is Sara's birthday"),
    ("what else do I know about her", "who is Sara", "what else do I know about Sara"),
    ("where does she live", "who is Sara", "where does Sara live"),
    ("what does he do", "who is Tom", "what does Tom do"),
    ("how far in total", "what do I know about running", "how far in total for running?"),
    ("what's the total", "what do I know about running", "what's the total for running?"),
    ("when was the last one", "what do I know about running", "when was the last one for running?"),
])
def test_a_follow_on_names_what_it_leans_on(question, previous, said):
    from tessellate.ai import composer

    got = composer.follow_on(question, [{"question": previous, "answer": "x"}])
    assert got is not None and got.question == said, got


@pytest.mark.parametrize("question", [
    "how far did I run in total", "when was the last one with Tom", "what time", "what is the weather", "who is Sara",
])
def test_a_question_with_its_own_subject_stands_alone(question):
    from tessellate.ai import composer

    got = composer.follow_on(question, [{"question": "what do I know about running", "answer": "x"}])
    assert got is None or got.kind != "pronoun", got


# C9. A day a preposition of aim leads is where something is headed, not the day it happened.

@pytest.mark.parametrize("question", ["when did I call mum", "when did I last call mum", "when did I phone mum"])
def test_a_day_the_sentence_aims_at_is_not_the_day_of_the_event(notebook, question):
    said, _ = notebook(question)
    assert "26 October" in said and "2025" not in said and "25 December" not in said, said
    assert "coming for Christmas" in said, said


# C10 and C11. A note open is answered from that note: a line in a script with no spaces is a
# sentence, not a title, and no question about "this" is a search or the world.

@pytest.fixture
def opened(client, session, monkeypatch):
    ids = seed_c.seed(session)
    go = seed_c.asker(client, monkeypatch)
    return lambda key, question: go(question, open_id=ids[key])[0]


@pytest.mark.parametrize("question", [
    "what is this note about", "summarise this", "tell me more", "what is this", "what's in here", "explain this", "tl;dr",
])
def test_a_japanese_note_open_is_quoted_not_called_a_title(opened, question):
    said = opened("jp1", question)
    assert "今日は雨が降っていたので" in said, said
    assert "only a title" not in said and "general knowledge" not in said and "。." not in said, said


@pytest.mark.parametrize("question", [
    "what dates are in this", "which dates does it mention", "any dates in here", "are there any dates in this", "what dates are mentioned",
])
def test_a_dates_question_with_a_note_open_reads_that_note(opened, question):
    assert "4 November 2026" in opened("dentist", question)
    assert "does not give a date" in opened("jp1", question)
    assert "parser" not in opened("dentist", question) and "pickup" not in opened("dentist", question)


@pytest.mark.parametrize("question", ["what is this", "what is this note about", "tell me more", "summarise this"])
def test_a_title_only_note_open_says_so_never_the_world(opened, question):
    said = opened("weekend", question)
    assert "only a title" in said and "general knowledge" not in said, said


def test_a_sentence_ends_at_a_full_width_stop():
    from tessellate.ai import composer

    view = composer.read_note({"id": 1, "content": "今日は雨が降っていたので、家で読書をした。村上春樹の新しい本を読み始めた。", "created_at": "2026-10-22T20:00:00"}, 0)
    assert [s.text for s in view.sentences] == ["今日は雨が降っていたので、家で読書をした。", "村上春樹の新しい本を読み始めた。"]


# C8. One stem for a word and its plural; a plural noun leads with the notes that say it as typed.

@pytest.mark.parametrize("plural, singular", [
    ("meetings", "meeting"), ("bookings", "booking"), ("buildings", "building"), ("paintings", "painting"),
    ("books", "book"), ("notes", "note"), ("recipes", "recipe"), ("trips", "trip"),
])
def test_a_plural_and_its_word_share_a_stem(plural, singular):
    from tessellate.ai import composer

    assert composer._stem(plural) == composer._stem(singular)


@pytest.mark.parametrize("question", [
    "what have I written about meetings", "what do I know about meetings", "tell me about meetings", "any meetings", "meetings",
])
def test_a_plural_subject_is_not_called_missing(notebook, question):
    said, _ = notebook(question)
    assert "None of your notes mention" not in said and "Do you remember roughly" not in said, said
    assert "meeting" in said.lower(), said


@pytest.mark.parametrize("question", ["what do I know about books", "tell me about books", "what have I written about books"])
def test_a_plural_noun_leads_with_the_notes_that_say_it(notebook, question):
    said, _ = notebook(question)
    assert said.index("Piranesi") < (said.index("Lisbon") if "Lisbon" in said else 10**6), said
    assert "lisbon notes go together" not in said, said


# C7. A question that names a note by its title is answered from that note.

@pytest.mark.parametrize("question, expect", [
    ("what is Tom's note about", "data team at Vireo"), ("what does the Tom note say", "data team at Vireo"),
    ("what is in the Tom note", "data team at Vireo"), ("tell me about the Tom note", "data team at Vireo"),
    ("what is in the note called Tom", "data team at Vireo"), ("summarise the Tom note", "conference in June"),
    ("what is in the Sara note", "your sister"), ("what does the Sara note say", "your sister"),
    ("what is Sara's note about", "your sister"), ("read the Sara note", "your sister"), ("explain the note titled Sara", "your sister"),
])
def test_a_titled_note_is_read_when_it_is_named(notebook, question, expect):
    said, _ = notebook(question)
    assert expect in said and "Gift ideas" not in said and "called" not in said, said


@pytest.mark.parametrize("question", ["what is in the shopping note", "what is in the xyzzy note"])
def test_a_note_name_no_title_holds_falls_to_the_search(notebook, question):
    said, _ = notebook(question)
    assert "Gift ideas" not in said or "shopping" in said or "xyzzy" in said, said


# C13. The weather does not take "you"; a date-only heading line is the note's day, not a fact.

@pytest.mark.parametrize("line, said", [
    ("Rained all day, baked banana bread and watched Arrival.", "it rained all day, and you baked banana bread and watched Arrival."),
    ("Snowed all morning.", "it snowed all morning."),
])
def test_a_weather_verb_takes_it_not_you(line, said):
    from tessellate.ai import composer_digest_sentences

    assert composer_digest_sentences._second_person(line) == said


@pytest.mark.parametrize("question", [
    "what do I know about Arrival", "tell me about my diary", "what did I write about October", "what did I do on 24 October",
    "what did I do last Saturday",
])
def test_no_answer_says_you_rained_or_a_day_has_itself(notebook, question):
    said, _ = notebook(question)
    assert "you rained" not in said and "24 October has" not in said and "has Saturday 24 October" not in said, said


# C14. A group's line names the notes that carry the tag, and says how the others are in it.

def test_a_shared_tag_is_said_of_its_holders_only():
    from tessellate.ai import composer_frame

    notes = [
        {"id": 1, "content": "Meeting\n\nWeekly sync.", "tags": ["meeting"], "category": "Work"},
        {"id": 2, "content": "Meeting with Priya\n\nAtlas scope.", "tags": ["meeting", "atlas"], "category": "Work"},
        {"id": 3, "content": "Project Atlas\n\nShip in November.", "tags": ["atlas", "work"], "category": "Work"},
    ]
    group = composer_frame.Group([1, 2, 3], "meeting", "share #meeting", 1.0, "also", links=[(2, 3)])
    line = composer_frame.group_line(group, notes, "work")
    assert line.index("Meeting and") < line.index("Project Atlas"), line
    assert "share #meeting: " in line and "Project Atlas is linked to them" in line, line
    assert "share #meeting: Meeting, Project Atlas" not in line, line


def test_a_tag_all_carry_is_said_of_all():
    from tessellate.ai import composer_frame

    notes = [{"id": i, "content": f"Note {i}\n\nbody", "tags": ["gym"], "category": "Health"} for i in (1, 2, 3)]
    line = composer_frame.group_line(composer_frame.Group([1, 2, 3], "gym", "all tagged #gym", 1.0, "also"), notes, "gym")
    assert "linked to" not in line and "all tagged #gym" in line, line


# C15. A count of a doing counts every dated line, and a count line is that many doings.

@pytest.mark.parametrize("question", [
    "how many times did I run", "how often do I run", "how many times have I run", "how often did I run",
])
def test_a_doing_is_counted_over_every_note(notebook, question):
    said, _ = notebook(question)
    for day in ("3 October", "17 October", "25 October", "30 October"):
        assert day in said, said
    assert "five times" in said and "18 July" not in said, said


@pytest.mark.parametrize("question", ["how long since I last ran", "how long since I ran", "how long has it been since I ran"])
def test_the_last_run_is_the_last_dated_one(notebook, question):
    said, _ = notebook(question)
    assert "25 October" in said and "yesterday" not in said, said


def test_a_count_in_one_line_is_that_many_doings():
    import datetime as _dt

    from tessellate.ai import composer, composer_doings

    note = {"id": 1, "content": "# Weekly review\n\nRan twice, prepared the Atlas beta and booked nothing.", "created_at": "2026-10-30T20:00:00"}
    view = composer.read_note(note, 0)
    _lemma, _past, forms = composer_doings._forms("run")
    done = composer_doings.doings([view], forms, [], _dt.date(2026, 10, 31))
    assert [(d.day, d.times) for d in done] == [(_dt.date(2026, 10, 30), 2)]


# C16. The lead is the sentence that holds the asked slot: the doing for "when did I", the length for "how long".

@pytest.mark.parametrize("question", [
    "when did I bake banana bread", "when did I last bake banana bread", "when was it I baked banana bread",
])
def test_when_did_i_leads_with_the_sentence_that_says_the_doing(notebook, question):
    said, _ = notebook(question)
    assert "24 October" in said and "you baked banana bread" in said and "3 ripe bananas" not in said, said


@pytest.mark.parametrize("question", ["how long do I bake banana bread", "how long should I bake banana bread", "how long does banana bread bake"])
def test_how_long_leads_with_the_length(notebook, question):
    said, _ = notebook(question)
    #: The voice pass (F7) names the source first ("Your notes say 55 minutes, in ..."); the length still leads.
    assert "55 minutes" in said.lstrip().split(",")[0] and "Bake at 175C for 55 minutes" in said, said


@pytest.mark.parametrize("word, stem", [("baked", "bake"), ("liked", "like"), ("named", "name"), ("hoped", "hope"), ("hated", "hate")])
def test_a_short_past_form_folds_to_its_verb(word, stem):
    from tessellate.ai import composer

    assert composer._stem(word) == composer._stem(stem)


@pytest.mark.parametrize("word", ["ahead", "bread", "need", "shed", "used", "tied"])
def test_a_word_that_only_ends_in_ed_is_left_whole(word):
    from tessellate.ai import composer

    assert composer._stem(word) == word


# C17 and C47. "Short version", "gist" and "tl;dr" are summarise asks; the chips under an answer are questions it answers.

@pytest.mark.parametrize("question", [
    "give me the short version of Project Atlas", "the gist of Project Atlas", "tl;dr Project Atlas", "Project Atlas in a sentence",
    "summarise Project Atlas", "the short version of Project Atlas",
])
def test_a_summary_ask_does_not_make_its_own_word_a_term(notebook, question):
    said, _ = notebook(question)
    assert "Beta on 10 November" in said, said
    for refusal in ("reference to", "do not mention", "do not talk about", "None of these"):
        assert refusal not in said, said


def _chips(events):
    return next(e for e in events if e["type"] == "grounding").get("next", [])


@pytest.mark.parametrize("question", [
    "what do I know about sourdough", "what do I know about Lisbon", "what do I know about running", "tell me about Tom",
    "what do I know about books", "what do I know about the dentist",
])
def test_every_chip_offered_is_answered(notebook, question):
    _said, events = notebook(question)
    chips = _chips(events)
    assert chips, question
    for chip in chips:
        if chip.startswith("Open "):
            continue
        said, _ = notebook(chip)
        for refusal in ("reference to", "None of these", "do not mention", "I looked, but nothing", "has anything left to tick", "“else”"):
            assert refusal not in said, (question, chip, said)


@pytest.mark.parametrize("question", ["what do I know about sourdough", "what do I know about Lisbon", "tell me about Tom"])
def test_what_is_left_is_offered_only_for_a_note_with_a_list(notebook, question):
    _said, events = notebook(question)
    left = [c for c in _chips(events) if c.startswith("What is left in")]
    assert not left or "packing" in left[0].lower(), left


def test_a_name_in_a_chip_keeps_its_capital(notebook):
    _said, events = notebook("tell me about Tom")
    assert not [c for c in _chips(events) if " tom" in c], _chips(events)


# C6. One count: the pattern line counts the notes the opening counts.

@pytest.mark.parametrize("question", [
    "what have I written about uni", "what do I know about uni", "tell me about uni", "what do I know about cloud",
    "what have I written about university", "anything about uni",
])
def test_the_opening_count_and_the_times_line_agree(notebook, question):

    said, _ = notebook(question)
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    opening = re.search(r"\b(?:have|are|is|there are)?\s*(one|two|three|four|five|six|seven|eight|nine|ten) notes? about", said, re.I)
    times = re.search(r"\w+ has come up (\w+) times", said)
    if opening and times:
        assert words[opening.group(1).lower()] == words[times.group(1).lower()], said


# INBOX 1495. A Japanese line is never "1 word"; a long line is named by a short form; the head's dot.

@pytest.mark.parametrize(("text", "words"), [
    ("", 0), ("hello", 1), ("two words", 2), ("今日は雨", 4), ("考え：仕事を済ませてから、練習", 13),
    ("buy 牛乳 and 卵", 5), ("  spaced   out  ", 2), ("カタカナ", 4), ("한국어 단어", 2),
])
def test_a_word_count_counts_cjk_by_character(text, words):
    from tessellate.ai import utilities
    from tessellate.core import cjk

    assert cjk.word_count(text) == words
    assert utilities.counts(text)["words"] == words


@pytest.mark.parametrize("line", [
    "考え：仕事を済ませてから、練習としてゴルフを数球打った（笑）",
    "今日は雨が降っていたので傘を持って出かけました、そして駅まで歩いた",
    "メモ：明日の会議の資料を準備する必要がある、忘れないように",
])
def test_a_long_line_with_no_spaces_is_named_by_a_short_form(line):
    from tessellate.ai import realise

    short = realise.cut_title(line, 60)
    assert short.endswith("…") and 4 <= len(short) <= 21, short
    assert line.startswith(short.removesuffix("…"))


def test_a_short_title_is_kept_whole():
    from tessellate.ai import realise

    assert realise.cut_title("Atlas retro meeting", 60) == "Atlas retro meeting"
    assert realise.cut_title("買い物リスト", 60) == "買い物リスト"


def test_the_greeting_names_a_japanese_note_by_a_short_form(client, session, monkeypatch):
    from tessellate.core.database import Entry

    session.add(Entry(content="考え：仕事を済ませてから、練習としてゴルフを数球打った（笑）", created_at=seed_c.NOW))
    session.commit()
    said = seed_c.asker(client, monkeypatch)("hello")[0]
    assert "考え：仕事を済ませてから…" in said and "ゴルフ" not in said, said


def test_no_surface_counts_words_by_its_own_split():

    from tests._app_js import app_js_text

    text = app_js_text()
    own = re.findall(r"[^\n]*(?:\.match\(/\\S\+/g\)|split\(/\\s\+/\))[^\n]*\.length[^\n]*word[^\n]*", text, re.I)
    assert not own, own[:3]


def test_the_head_dot_is_drawn_between_shown_chips_only():
    from pathlib import Path

    # Spaces around combinators are dropped: the boot CSS budget keeps some
    # selectors compact, and the rule is the same either way.
    css = re.sub(r"\s*([>~+])\s*", r"\1", Path("frontend/css/04-chat-dock-appearance.css").read_text(encoding="utf-8"))
    # The window's popover lies in the row too and takes no dot.
    # Both chips are named: counted as `:nth-child()` of anything, every insert in the app restyled its page (test_css_invalidation).
    for chip in ("chat-usage", "chat-compressed"):
        assert f'.chat-subline>.{chip}:nth-child(n + 2 of :not([hidden],[role="dialog"]))::before' in css.replace(", [", ",[").replace("n+2", "n + 2")
    assert ".chat-subline>*+*::before" not in css


# INBOX 1496. A vague pick is a pick; a caption is said once; no filler as a subject.

@pytest.mark.parametrize("question", [
    "errm a random ahh note", "a random note", "gimme a random ahh note lol", "give me any note", "pick a note for me",
    "any note will do", "some random old note", "open a random note", "can you pick a random note for me", "random note please",
])
def test_a_vague_pick_is_answered_as_one_of_your_notes(notebook, question):
    said, _ = notebook(question)
    assert said.startswith("Here is one of your"), said
    assert "nothing in your notes" not in said.lower()


@pytest.mark.parametrize("question", [
    "delete a random note", "a random note about cooking", "random thoughts about notes", "what is a random variable note",
    "tell me a random fact", "give me a note about Lisbon",
])
def test_a_pick_with_a_subject_or_an_act_is_no_pick(question):
    from tessellate.ai import slash

    assert slash.infer(question) is None, question


@pytest.mark.parametrize("caption", [
    "a photo of a grassy hill with blue arrows", "The image shows a photo of a grassy hill with blue arrows",
    "this picture of a grassy hill with blue arrows", "A photograph of a grassy hill with blue arrows",
    "a screenshot of a grassy hill with blue arrows",
])
def test_a_caption_that_names_its_kind_is_said_once(caption):
    import datetime as _dt

    from tessellate.ai import composer

    note = {"id": 1, "created_at": "2026-10-20T10:00:00", "tags": [], "content": (
        "Random ahh sketch\n\n![hill.png](/media/hill.png)\n\n"
        f'[Pictures in this note, as this app read them:\n- hill.png: shows {caption}; text in it: "CRAZZYYYY 67"]')}
    text = composer.compose("what is in my random ahh sketch note", [note], today=_dt.date(2026, 10, 31))["text"]
    assert not re.search(r"\b(picture|photo|image|screenshot)\b of an? (picture|photo|image|screenshot)\b", text, re.I), text
    assert "grassy hill" in text, text


def test_a_source_card_says_its_title_once_and_no_bare_kind_word():
    from tests._app_js import app_js_text

    text = app_js_text()
    assert "function sourceLines(content)" in text and "const lines = sourceLines(entry.content);" in text
    foot = text[text.index('foot.className = "chat-source-foot muted"') - 120 : text.index('foot.className = "chat-source-foot muted"') + 200]
    assert "if (source.url)" in foot and "group?.one" not in foot


# C48. "What's new with X", "news on X" and "where am I with X" are the latest-on-X ask.

@pytest.mark.parametrize("question, subject", [
    ("what's new with uni", "uni"), ("whats new with uni", "uni"), ("what is new with the Lisbon trip", "lisbon trip"),
    ("any news on Lisbon", "lisbon"), ("news about running", "running"), ("where am I with uni", "uni"),
    ("where am I at with my taxes", "taxes"), ("what's the latest on Lisbon", "lisbon"), ("what is the newest on uni", "uni"),
])
def test_a_news_ask_reads_its_subject_as_a_latest_ask_does(question, subject):
    from tessellate.ai import note_recency

    assert note_recency.status_subject(question) == subject


@pytest.mark.parametrize("question", ["what's new", "what is new with it", "I have a new note about cats", "what is new today", "where am I", "what's the latest"])
def test_no_news_subject_is_read_where_none_is_named(question):
    from tessellate.ai import note_recency

    assert note_recency.status_subject(question) == ""


@pytest.mark.parametrize("question", ["what's the latest on Lisbon", "what is new with the Lisbon trip", "any news on Lisbon", "where am I with Lisbon"])
def test_a_status_ask_never_leads_with_a_bare_checklist_item(notebook, question):
    said, _ = notebook(question)
    assert not said.lstrip().startswith(("Passport", "Charger", "Sunscreen")), said


@pytest.mark.parametrize("question", ["what's new with uni", "any news on uni", "where am I with uni"])
def test_a_news_ask_on_uni_leads_with_the_newest_uni_note(notebook, question):
    said, _ = notebook(question)
    assert "Back in July" not in said, said


# C19. "Notes mentioning X" asked as a question is the same listing in Ask and in Chat.

@pytest.mark.parametrize("question", [
    "what do my notes mentioning Lisbon say", "What do My notes mentioning lisbon saY??", "which notes mention Lisbon",
    "what do my notes containing Lisbon say", "which of my notes mention Lisbon", "what notes mention Lisbon",
])
def test_a_word_notes_question_lists_the_same_notes_in_ask_and_in_chat(client, session, monkeypatch, question):
    seed_c.seed(session)
    ask_said, _ = seed_c.asker(client, monkeypatch)(question)
    chat_said, _ = seed_c.asker(client, monkeypatch, chat=True)(question)
    assert ask_said.count("](#/notes/") >= 2, ask_said
    assert ask_said.count("](#/notes/") == chat_said.count("](#/notes/")


@pytest.mark.parametrize("question", ["what is due for uni", "what exams do I have", "what tests do I have coming up", "what is due this week"])
def test_a_due_ask_is_still_a_due_ask(question):
    from tessellate.ai import composer_lists

    assert composer_lists.computed_kind(question) in {"due_for", "dates"}, question


# C26. "Which is the main note" is the defining note of the subject, never "your newest notes".

_UNI = [{"question": "what do I know about uni", "answer": "x"}]


@pytest.mark.parametrize("question", [
    "which is the main note", "which one is the defining note", "which note is the best one", "what's the key note", "whats my main note",
    "which is the central note?", "and which is the principal note", "which is the top note",
])
def test_a_defining_note_ask_leans_on_the_subject_before_it(question):
    from tessellate.ai import composer

    follow = composer.follow_on(question, _UNI)
    assert follow is not None and follow.question == "what do I know about university", (question, follow)


@pytest.mark.parametrize("question, subject", [
    ("which is the main note on uni", "university"), ("which note is the key one for sourdough", "sourdough"), ("what's the best note about Lisbon", "Lisbon"),
])
def test_a_defining_note_ask_names_its_own_subject(question, subject):
    from tessellate.ai import composer

    follow = composer.follow_on(question, None)
    assert follow is not None and follow.question.endswith(subject) or subject == "university" and follow.question.endswith("uni"), (question, follow)


@pytest.mark.parametrize("question", ["what is the main idea of my notes", "which is the best note ever written", "which is the main character", "the main note"])
def test_other_main_questions_are_not_a_defining_ask(question):
    from tessellate.ai import composer

    assert composer.follow_on(question, _UNI) is None, question


def test_a_defining_note_ask_after_the_uni_overview_never_lists_the_newest_notes(notebook):
    first, _ = notebook("what do I know about uni")
    said, _ = notebook("which is the main note", history=[{"question": "what do I know about uni", "answer": first}])
    assert "five newest" not in said and "couldn't find" not in said, said


# C18. "What am I reading" is the Books note, not a question another note asks.

@pytest.mark.parametrize("question", [
    "what am I reading", "What am I reading?", "what am I reading right now", "what am I reading at the moment",
    "what am I currently reading",
])
def test_what_am_i_reading_is_the_books_note(notebook, question):
    said, _ = notebook(question)
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of"). The same for the other changed asserts in this file.
    assert "Books note" in cite_marks.plain(said) and "Ice Breakers" not in said, said


@pytest.mark.parametrize("question", ["what is reading", "what am I reading about", "what was I reading in September", "what am I rereading"])
def test_media_kind_leaves_other_questions_as_they_are(question):
    from tessellate.ai import question_noise

    assert question_noise.media_kind(question) == question


# C30. "What do I spend on X" reads "X about $N a week" as the rate it is.

@pytest.mark.parametrize("question, said", [
    ("what do I spend on groceries", "groceries about $80 a week"), ("how much do I spend on groceries a week", "groceries about $80 a week"),
    ("what do I spend on rent", "rent $1,200 a month"), ("what do I spend on rent a month", "rent $1,200 a month"),
    ("how much do I spend on rent", "rent $1,200 a month"), ("What do I spend on Groceries?", "groceries about $80 a week"),
])
def test_a_spend_ask_reads_a_standing_amount_as_a_rate(notebook, question, said):
    said_back, _ = notebook(question)
    assert said in said_back and "found no amounts" not in said_back, said_back


@pytest.mark.parametrize("question", ["what is my total spend", "how much do I spend", "total spend"])
def test_a_total_spend_ask_says_the_priced_and_the_regular_amounts(notebook, question):
    said, _ = notebook(question)
    assert "rent $1,200 a month and groceries about $80 a week" in said and "passport $193" in said, said


def test_a_spend_ask_with_no_rate_and_no_amount_says_so(notebook):
    said, _ = notebook("what do I spend on the dentist")
    #: The notebook holds other amounts, so the line says it could not tell which were on the dentist (L-chat-1103, the W34 wording).
    assert "could not tell which were spent on the dentist" in said, said


# C28. A quote is the note's own words; a day is said once.

@pytest.mark.parametrize("question", [
    "what do I know about running", "what is in my running plan", "tell me about running", "what have I written about running", "running",
])
def test_a_quoted_line_keeps_the_note_s_own_words_and_gives_the_date_outside(notebook, question):
    said, _ = notebook(question)
    assert "“Tuesday 5 km easy. Saturday 3 October long run”" not in said, said
    if "Saturday long run" in said:
        #: A quote is verbatim and contiguous (bt-compcomp-1109 item 4): "Thursday intervals" sits between the two, so each is quoted alone.
        assert "“Tuesday 5 km easy. Saturday long run”" not in said and "“Saturday long run”, the Saturday being 3 October" in said, said


def test_a_pinned_weekday_leaves_the_quotation_and_is_said_after_it():
    from tessellate.ai import composer_digest_tense

    assert composer_digest_tense._unpinned("Tuesday 5 km easy. Saturday 3 October long run") == (
        "Tuesday 5 km easy. Saturday long run", ", the Saturday being 3 October")
    assert composer_digest_tense._unpinned("Bake on Sunday") == ("Bake on Sunday", "")


@pytest.mark.parametrize("question", ["when did I last run", "when did I run", "what day did I last run"])
def test_a_day_is_said_once_in_a_when_answer(notebook, question):

    said, _ = notebook(question)
    lead = said.split("\n")[0]
    days = re.findall(r"\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December)\b", lead)
    assert len(days) == len(set(days)), lead


@pytest.mark.parametrize("text, said", [
    ("Felt good after the run on Sunday 25 October, 6 km", True), ("Felt good after the run on 25 October", True),
    ("Felt good after the run", False), ("Ran on 5 October", False), ("Ran on 125 October", False),
])
def test_a_fact_that_names_the_day_is_not_given_it_again(text, said):
    import datetime as _dt

    from tessellate.ai import composer_digest_sentences

    assert composer_digest_sentences._says_day(text, _dt.date(2026, 10, 25), _dt.date(2026, 10, 31)) is said


# C20. A derived line is said only of what the question asked about.

@pytest.mark.parametrize("question", ["what do I know about money", "what have I written about money", "tell me about money", "what do my notes say about rent"])
def test_a_budget_note_is_not_a_purchase_with_nothing_yet(notebook, question):
    said, _ = notebook(question)
    assert "Nothing yet" not in said and "where or when" not in said, said


@pytest.mark.parametrize("question", [
    "how much do the flights to Lisbon cost", "what do the flights cost", "how much is the Lisbon trip", "what does the hotel cost",
])
def test_a_price_question_does_not_offer_to_track_spending(notebook, question):
    said, _ = notebook(question)
    assert "log your spending" not in said, said


@pytest.mark.parametrize("question", [
    "what words have I learned in Spanish", "which Spanish words do I know", "list the Spanish words I have learned", "what Spanish have I learned",
])
def test_words_learned_are_not_things_to_try_or_to_give_a_note(notebook, question):
    said, events = notebook(question)
    assert "Remind you to try" not in said and "of its own" not in said, said


def test_a_list_of_things_to_try_still_offers_the_reminder():
    from tessellate.ai import composer_digest

    assert composer_digest._TO_TRY.search("what hobbies do I want to try?")
    assert composer_digest._TO_TRY.search("what should I try next")
    assert not composer_digest._TO_TRY.search("what words have I learned in Spanish")


def test_the_gaps_of_a_topic_are_said_when_the_question_names_the_topic(notebook):
    said, _ = notebook("what do I know about the dentist")
    assert "Nothing yet on assessments" not in said, said


# C21. A question put to the assistant is answered by it, never from the nearest note.

ADDRESSED = [
    "do you like me", "do you love me", "Do you know me?", "do u like me", "do you trust me",
    "do you even like me", "what do you think", "what do you think?", "what do u reckon", "how do you feel",
    "how do you feel about me", "are you smart", "are u happy", "are you really clever lol",
]
JIBES = ["ur mum", "your mum", "ur mom is fat", "ya dad", "Ur mum lol", "youre mum"]


@pytest.mark.parametrize("question", ADDRESSED)
def test_a_question_to_the_assistant_is_social_not_a_search(question):
    from tessellate.ai import intent, question_noise

    assert question_noise.social_kind(question) == "who", question
    assert intent.classify(question) == intent.SMALLTALK, question


@pytest.mark.parametrize("question", ADDRESSED + JIBES)
def test_a_question_to_the_assistant_quotes_no_note(notebook, question):
    said, _ = notebook(question)
    for word in ("pickup", "Vireo", "Tokyo", "jazz", "Gift ideas", "lentils", "Christmas"):
        assert word not in said, said


@pytest.mark.parametrize("question", [
    "what do you think about Lisbon", "do you know when the dentist is", "do you remember what mum said", "what do you want me to buy for Sara",
    "what did mum say", "what is my mum's birthday", "how do you spell ventana", "are you free on Saturday",
])
def test_a_question_with_a_subject_stays_a_question_about_the_notes(question):
    from tessellate.ai import question_noise

    assert question_noise.social_kind(question) is None, question


@pytest.mark.parametrize("question", JIBES)
def test_a_jibe_is_asked_back_even_when_a_note_holds_the_word(notebook, question):
    said, events = notebook(question)
    assert "?" in said, said
    assert "three notes" not in said and "Gift ideas" not in said, said


# C22. A note that only mentions the subject gives the sentence that mentions it.

@pytest.mark.parametrize("question", [
    "what do I know about sourdough", "tell me about sourdough", "what have I written about sourdough", "what do my notes say about sourdough",
    "sourdough", "anything on sourdough",
])
def test_a_passing_mention_says_its_matching_sentence_not_its_opening_one(notebook, question):
    said, _ = notebook(question)
    assert "birthday" not in said and "your sister" not in said, said
    assert "jazz and the sourdough" in said, said


def test_a_note_about_the_subject_keeps_all_its_sentences(notebook):
    said, _ = notebook("what do I know about running")
    assert "5 km in 28 minutes" in said and "knee a bit sore" in said, said


# C25. A retry rewords the frames only: the same counts, names and dates on every attempt.

def _attempts(client, question, n=6):
    import json

    said = []
    for attempt in range(n):
        body = {"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False, "attempt": attempt}
        text = ""
        with client.stream("POST", "/chat/stream", json=body) as response:
            for line in response.iter_lines():
                if line.strip() and (event := json.loads(line)).get("type") == "answer":
                    text += event["delta"]
        said.append(text)
    return said


@pytest.mark.parametrize("question", [
    "what have I written about uni", "what about uni", "what do I know about Lisbon", "what about social connections", "what do I know about running",
])
def test_a_retry_says_the_same_numbers_and_the_same_notes(notebook, client, question):

    said = _attempts(client, question)
    figures = [sorted(set(re.findall(r"\b\d[\d,.]*\b", t))) for t in said]
    #: The count's own word ("three") is in the frame; the digits are the facts.
    assert all(f == figures[0] for f in figures), (figures, said)
    counts = {m.group(1).lower() for t in said for m in re.finditer(r"\b(one|two|three|four|five|six|seven|eight|nine|ten) notes?\b", t, re.I)}
    assert len(counts) <= 1, (counts, said)


@pytest.mark.parametrize("opening, count", [
    ("you have three notes about uni.", 3), ("your notes on uni: three notes.", 3), ("on uni you've written four notes.", 4),
    ("there are 12 notes about uni.", 12), ("nothing here.", None), ("your notes on uni: none.", None),
])
def test_the_opening_count_is_read_in_every_wording(opening, count):
    from tessellate.ai import composer_digest_insight

    assert composer_digest_insight._opening_count(opening) == count


# C27. "What did I do" over several days says what the notes hold, not that they were made.

@pytest.mark.parametrize("question", [
    "what did I do last weekend", "what did I get up to last weekend", "what have I been up to last weekend", "what was I doing last weekend",
])
def test_a_what_did_i_do_over_days_says_what_the_notes_say(notebook, question):
    said, _ = notebook(question)
    assert "baked banana bread" in said and "6 km without stopping" in said, said
    assert "made the note" not in said, said


@pytest.mark.parametrize("question", ["what did I make last weekend", "what did I create last weekend", "what notes did I add last weekend"])
def test_a_what_did_i_make_stays_the_creation_log(notebook, question):
    said, _ = notebook(question)
    assert "made the note" in said, said


# A streak's start is worked out, whatever word asks for it.

@pytest.mark.parametrize("question", [
    "when did I start learning Spanish", "when did I begin learning Spanish", "when did I first start Spanish", "when did I start learning spanish?",
])
def test_a_streak_note_gives_the_day_it_began_not_the_day_it_was_counted(notebook, question):
    said, _ = notebook(question)
    assert "About 14 September" in said, said
    assert "25 October" in said, said


def test_a_start_word_is_not_a_subject_of_a_when_ask():
    from tessellate.ai import composer_digest_members

    assert "start" not in composer_digest_members._subject("when did I start learning Spanish")
    assert "start" in composer_digest_members._subject("what do I know about the start")


# "How far in total" sums, in every wording of a total.

@pytest.mark.parametrize("question", [
    "how far in total", "how many km in total", "how far did I go in total", "how many kilometres altogether", "how far overall",
    "how far in total for running", "how far in all",
])
def test_a_total_asked_without_a_verb_is_summed_not_listed(notebook, question):
    said, _ = notebook(question)
    assert "19 k" in said and "Your notes record" in said, said


@pytest.mark.parametrize("question", ["how far is the station", "how many days in total"])
def test_a_total_of_something_else_is_not_a_measure_sum(notebook, question):
    said, _ = notebook(question)
    assert "Your notes record" not in said, said


# A day that has not come is answered with what is on it.

@pytest.mark.parametrize("question", [
    "what do I know about tomorrow", "tell me about tomorrow", "anything on tomorrow",
    "what have I got on tomorrow", "what can you tell me about tomorrow", "what do my notes say about tomorrow",
    "what does my notebook say about tomorrow", "what do my notes tell me about tomorrow", "what do my notes say on tomorrow",
])
def test_what_do_i_know_about_tomorrow_says_what_is_on_it(notebook, question):
    said, _ = notebook(question)
    assert "Remember to pay rent on the 1st" in said and "can't find" not in said, said


@pytest.mark.parametrize("question, kept", [
    ("what do I know about Christmas", "coming for Christmas"), ("what do I know about last week", "eleven notes"),
    ("what do I know about running", "8 km in 46 minutes"),
])
def test_a_topic_or_a_past_window_is_not_read_as_a_day_to_come(notebook, question, kept):
    said, _ = notebook(question)
    assert kept in said, said


# C29. A checklist's state is said, and a fact is not a thing left to do.

@pytest.mark.parametrize("question", ["what is left on it", "what do I still need to do", "what is left", "what do I need to do"])
def test_a_price_is_not_a_thing_left_to_do_on_an_open_note(notebook, question):
    said, _ = notebook(question, open_id=21)
    assert "Need to book the tram to Sintra" in said, said
    assert "Flights cost" not in said, said


@pytest.mark.parametrize("question", ["summarise this", "give me the gist of this", "what is in this note", "what's in this"])
def test_a_checklist_summary_says_how_many_are_ticked_and_which(notebook, question):
    said, _ = notebook(question, open_id=22)
    assert "five items, one ticked" in said and "Passport (ticked)" in said, said
    assert "Charger (ticked)" not in said, said


@pytest.mark.parametrize("text, owed", [
    ("Need to book the tram to Sintra.", True), ("Book the tram", True), ("Don't forget the charger", True), ("Please pay the invoice", True),
    ("Flights cost $420 return.", False), ("Staying at Hotel Alfama", False), ("The return flight is on Friday", False),
])
def test_only_an_owed_sentence_is_a_to_do(text, owed):
    from tessellate.ai import composer_open

    assert composer_open._to_do(text) is owed


# C23. "My X notes" is the set, and a summary shows no raw emphasis marks.

@pytest.mark.parametrize("question", [
    "summarise my social notes", "give me a summary of my social notes", "summarize my social notes", "summarise social notes",
])
def test_my_social_notes_summarises_every_note_filed_under_social_connections(notebook, question):
    said, _ = notebook(question)
    # Either of composer_study's two phrasings ("multihead" varies by seed).
    assert ("6 matching notes" in said or "6 notes match" in said) and "Ice Breakers" in said and "Complete Social Skills Guide" in said, said


@pytest.mark.parametrize("question", [
    "summarise the social skills guide", "summarise my social notes", "give me the short version of the social skills guide",
])
def test_a_summary_does_not_show_emphasis_asterisks_in_the_note_s_words(notebook, question):

    said, _ = notebook(question)
    #: The note's name is bold by design: "From your **X** note." and "(**X**)" (D25, fc7-1110), as "[**X**]" was.
    body = re.sub(r"\[\*\*[^\]]*\*\*\]|From your (?:note )?\*\*[^*]*\*\*(?: note)?\.|\(\*\*[^)]*\*\*\)", "", said)
    body = re.sub(r"^- \*\*[^*]+\*\*:", "-", body, flags=re.M)
    assert "**" not in body, said


# C24. A compare opens without claiming a process, and its side headings start with a capital.

_PROCESS = ("looked at", "could find", "this batch", "relevant notes", "recovered", "compiled", "documentation", "taking these", "i found")


@pytest.mark.parametrize("question", [
    "compare the Lisbon trip and the Tokyo trip", "compare Lisbon and Tokyo", "compare the sourdough starter and the sourdough loaf",
    "compare my running plan with my running log", "Lisbon vs Tokyo",
])
def test_a_compare_opens_without_claiming_a_process(notebook, question):
    said, _ = notebook(question)
    lead = said.split("\n")[0].lower()
    assert not any(p in lead for p in _PROCESS), said


@pytest.mark.parametrize("question", [
    "compare the sourdough starter and the sourdough loaf", "compare my running plan with my running log", "which is the soonest the dentist or the Lisbon trip",
])
def test_a_compare_s_side_headings_start_with_a_capital(notebook, question):

    said, _ = notebook(question)
    heads = re.findall(r"^\*\*([^*\n]+)\*\*$", said, flags=re.M)
    assert heads and all(h[:1].isupper() for h in heads), (heads, said)


def test_no_voice_of_the_compare_openers_claims_a_process():
    from tessellate.ai import composer_phrases

    for key in ("of_found", "across_found"):
        for lead in composer_phrases.phrase_options(key):
            assert not any(p in lead.lower() for p in _PROCESS), lead


# C33 to C44, the copy rows. Said in the notebook of `tests/_seed_1031c.py`, clock fixed.

_SMALL_DAY = re.compile(r"\b(?:january|february|april|june|july|august|september|october|november|december|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")


@pytest.mark.parametrize("question", [
    "what did I write in october", "what did i write in October", "what did I write last tuesday",
    "how long until the dentist", "how many days until the Lisbon trip", "how long until Project Atlas",
    "what did I write on 22 october",
])
def test_c35_a_month_or_weekday_keeps_its_capital(notebook, question):
    said, _ = notebook(question)
    head = said.split("\n\n", 1)[0]
    assert not _SMALL_DAY.search(head), head


@pytest.mark.parametrize("question", ["what did I write on 22 October", "what did I write on 22 oct", "what did I write on the 22nd of October"])
def test_c38_a_full_width_stop_is_not_followed_by_a_latin_one(notebook, question):
    said, _ = notebook(question)
    assert "。" in said and "。." not in said and "！." not in said, said


@pytest.mark.parametrize("question", [
    "what is left on the Lisbon packing list", "what is left on the packing list", "what is left in the todo",
    "what have I ticked off", "what do I still need to pack",
])
def test_c43_a_list_of_items_is_tight_bullets(notebook, question):
    said, _ = notebook(question)
    assert "\n\n- " not in said.split("\n\n", 1)[-1] or said.count("\n\n- ") <= 1, said


@pytest.mark.parametrize("question", ["what is the wifi password", "what is the dentist note", "what is the passport number"])
def test_c33_a_looked_up_fact_has_no_dangling_footer(notebook, question):
    said, _ = notebook(question)
    assert "search by meaning" not in said, said


@pytest.mark.parametrize("question", ["what do I know about Spanish", "what do I know about Spanish learning", "tell me about Spanish"])
def test_c33_the_words_only_footer_is_one_sentence(notebook, question):
    said, _ = notebook(question)
    footers = [p for p in said.split("\n\n") if "search by meaning" in p]
    assert footers in ([], ["Only one note has those words; search by meaning could find others."]), footers


@pytest.mark.parametrize("question", [
    "what did I write this week", "what did I write in October", "what do I have today", "what do I have on 14 November",
    "what did I write last tuesday", "how many days until Christmas", "how many days until the dentist", "plan my week",
])
def test_c34_a_list_or_a_count_has_no_opener_or_closer(notebook, question):
    said, _ = notebook(question)
    assert not re.match(r"(?:Here you are|Right, here you go|Sure|Of course|Okay|Here is what I have)\b", said), said
    assert "I am here if you need anything else" not in said, said


def test_c37_the_newest_lead_names_three_sides_and_the_rest_are_bullets(notebook):
    for question in ("what is my latest note about running", "what is my newest note about running", "which is my newest running note"):
        said, _ = notebook(question)
        lead = said.split("\n", 1)[0]
        #: Three notes at most are named; a fourth is a bullet only.
        assert lead.count(" against ") <= 1 and lead.count(" and ") <= 1, lead


@pytest.mark.parametrize("question", ["what is my longest note", "which is my longest note", "what is my longest note?"])
def test_c44_a_ranked_list_that_is_promised_is_written(notebook, question):
    said, _ = notebook(question)
    if "listed below" in said:
        assert said.count("](#/notes/") >= 3, said


@pytest.mark.parametrize("question", ["tell me a joke", "make me laugh", "got any jokes", "say something funny"])
def test_c46_a_joke_is_the_one_you_saved(notebook, question):
    said, _ = notebook(question)
    assert "scarecrow" in said and "better finder" not in said, said


# C31. A title-less note is named one way: its own words, never "Untitled", never said twice.

@pytest.mark.parametrize("question", ["what did I write this week", "what did I write in the last 7 days", "what have I written this week"])
def test_c31_a_one_line_label_note_in_a_list_is_never_untitled(notebook, question):
    said, _ = notebook(question)
    assert "Untitled" not in said, said
    assert "[“Idea: a podcast about local history”](#/notes/" in said, said
    assert said.count("a podcast about local history") == 1, said


@pytest.mark.parametrize("question", ["tell me the scarecrow joke", "what does the scarecrow joke say", "tell me a joke about the scarecrow"])
def test_c31_a_note_is_not_named_by_the_words_it_then_says(notebook, question):
    said, _ = notebook(question)
    assert "From why did" not in said and said.lower().count("why did the scarecrow") == 1, said


@pytest.mark.parametrize("question", ["who is Doug", "who's Doug", "tell me about Doug", "what do I know about Doug"])
def test_c31_a_pronoun_line_names_the_note_it_was_about(notebook, question):
    said, _ = notebook(question)
    assert "Sourdough starter" in said and "Doug" in said, said
    assert "Yours is called Doug" not in said, said


# C32. A reporting frame wraps speech only: a list heading, a noun phrase and a present need are not.

@pytest.mark.parametrize("question", ["what about social connections", "what do I know about social connections", "tell me about social connections"])
def test_c32_a_list_says_whose_it_is_and_never_that_you_said_it(notebook, question):
    said, _ = notebook(question)
    assert not re.search(r"(?i)you (?:mentioned|noted|wrote|said)[^.\n]*questions to ask", said), said
    #: 1743: a woven overview says it mid-sentence ("Soon after, your Ice Breakers note lists ..."), so the capital is not asked.
    assert "your ice breakers note lists three questions to ask:" in cite_marks.plain(said).lower().replace("\n", " ") or "social" not in question, said


@pytest.mark.parametrize("question", ["what do I know about the dentist", "tell me about the Lisbon trip", "what do I know about Lisbon", "what have I written about the dentist"])
def test_c32_a_noun_phrase_is_not_a_speech_act(notebook, question):
    said, _ = notebook(question)
    assert not re.search(r"(?i)you (?:jotted|wrote) down (?:dentist|flying)", said), said


@pytest.mark.parametrize("question", ["what do I know about Spanish", "what do I know about learning Spanish", "tell me about Spanish"])
def test_c32_a_note_under_a_month_old_keeps_its_present_tense(notebook, question):
    said, _ = notebook(question)
    assert "learning Spanish with Duolingo" in said and "You were learning" not in said, said


# C39. Notes filed under a topic are not regrouped under a name from a body; a non-Latin body is shown whole.

@pytest.mark.parametrize("question", [
    "what have I saved about courses & study?", "what have I saved about courses and study", "what do I have on courses & study",
])
def test_c39_a_filed_topic_is_not_grouped_by_a_proper_noun(notebook, question):
    said, _ = notebook(question)
    assert "**Atlas**" not in said and "There are one more" not in said, said
    if "日本語の勉強" in said:
        assert "ひらがなを練習した" in said, said


# C40. One bracket style per answer: a titled citation beside a day-named one makes both bold.

@pytest.mark.parametrize("question", ["what are the three gates", "what are the 3 gates", "what are the gates", "what do I know about three lectures"])
def test_c40_citations_in_one_answer_share_a_style(notebook, question):
    said, _ = notebook(question)
    plain = re.findall(r" \[your note, [^\]]*\]", said)
    bold = re.findall(r" \[\*\*[^\]]*\*\*\]", said)
    assert not (plain and bold), said


def test_c40_a_titled_citation_beside_a_day_named_one_makes_both_bold(notebook):
    said, _ = notebook("what are the three gates")
    #: D25 (fc7-1110) took the bracketed name off the quote: the intent left is one style, and no day-named bracket.
    assert not re.search(r" \[(?:your note, |\*\*)[^\]]*\]", said), said


# C41. Acts name things as the app does and say what they did not read.

@pytest.fixture
def chat_notebook(client, session, monkeypatch):
    seed_c.seed(session)
    return seed_c.asker(client, monkeypatch, chat=True)


@pytest.mark.parametrize("question", ["pin the budget note", "pin the Budget note", "favourite the budget note"])
def test_c41_a_pin_is_named_as_the_favourites_menu_names_it(chat_notebook, question):
    said, events = chat_notebook(question)
    labels = " ".join(str(e.get("label", "")) for e in events)
    assert "Favourites" in said and "Add the note" in labels and "to Favourites" in labels, (said, labels)
    assert "Pin the note" not in labels, labels


def test_c41_an_unpin_takes_the_note_out_of_favourites(chat_notebook):
    chat_notebook("pin the budget note")
    said, events = chat_notebook("unpin the budget note")
    labels = " ".join(str(e.get("label", "")) for e in events)
    assert "out of Favourites" in labels, (said, labels)


@pytest.mark.parametrize("question", ["tick off passport on the Lisbon packing list", "tick off the passport on my Lisbon packing list"])
def test_c41_a_ticked_item_is_said_to_be_ticked_not_missing(chat_notebook, question):
    said, _ = chat_notebook(question)
    assert "already ticked" in said and "found no" not in said, said


@pytest.mark.parametrize("question", ["tick off the charger", "mark charger done", "check off the charger"])
def test_c41_a_second_tick_says_it_is_already_ticked(chat_notebook, client, question):
    first, events = chat_notebook(question)
    assert "mark" in first.lower() and "confirm" in first.lower(), first  # waits (owner, 2026-11-10)
    confirmed(client, list(events))
    said, _ = chat_notebook(question)
    assert "already ticked" in said and "found no" not in said, said


@pytest.mark.parametrize("question", ["tick off the umbrella", "tick off the zebra crossing"])
def test_c41_an_item_that_is_nowhere_is_still_not_found(chat_notebook, question):
    said, _ = chat_notebook(question)
    assert "already ticked" not in said, said


@pytest.mark.parametrize("question", ["remind me to run on Tuesday", "remind me to stretch on Wednesday", "set a reminder for the dentist on 4 November"])
def test_c41_a_clock_that_was_not_said_is_named_the_default(chat_notebook, question):
    said, _ = chat_notebook(question)
    assert "(the default)" in said, said


@pytest.mark.parametrize("question", ["remind me to run on Tuesday at 9", "set a reminder for the dentist on 4 November at 9", "remind me in 2 hours to stretch", "remind me at 5pm to call mum"])
def test_c41_a_clock_that_was_said_is_not_called_the_default(chat_notebook, question):
    said, _ = chat_notebook(question)
    assert "(the default)" not in said, said


# C42. The same next-ask strip in both boxes, one phrasing per kind of ask.

def _nexts(events):
    return [n for e in events if e.get("type") == "grounding" for n in (e.get("next") or [])]


def _frame(chip: str) -> str:
    said = chip.lower().replace("what's", "what is")
    return re.split(r"\s(?:about|on|in|with)\s|[“\"]", said)[0].strip()


C42_QUESTIONS = [
    "what do I know about social connections", "what do I know about sourdough", "what do I know about Lisbon",
    "who is Tom", "what do my notes say about running", "what do I know about conversation",
]


@pytest.mark.parametrize("question", C42_QUESTIONS)
def test_c42_a_kind_of_next_ask_is_offered_once(notebook, question):
    _, events = notebook(question)
    chips = _nexts(events)
    frames = [_frame(c) for c in chips]
    assert len(frames) == len(set(frames)), chips


@pytest.mark.parametrize("question", C42_QUESTIONS)
def test_c42_chat_and_ask_offer_the_same_next_asks(client, session, monkeypatch, question):
    seed_c.seed(session)
    ask_said, ask_events = seed_c.asker(client, monkeypatch)(question)
    chat_said, chat_events = seed_c.asker(client, monkeypatch, chat=True)(question)
    assert _nexts(chat_events) == _nexts(ask_events), (ask_said, chat_said)
    #: Every meta says composed. It was `== [True]`, one meta; a composed answer that links notes sends a second, with
    #: those notes as records (L-chat-962, `chat_turn._linked_records`), so the intent (no model, composed) is now per meta.
    composed = [e.get("composed") for e in chat_events if e.get("type") == "meta"]
    assert (composed and all(composed)) or not _nexts(chat_events)


# C49. A link's reason is said: a link question reads the link table, never the body.

@pytest.mark.parametrize("question", [
    "why did I link the packing list to the Lisbon trip", "why are the packing list and the Lisbon trip linked",
    "how are the Lisbon notes connected", "what links the packing list and the Lisbon trip",
    "how is the packing list connected to the Lisbon trip", "why is the packing list linked to the Lisbon trip?",
])
def test_c49_a_link_question_says_the_reason(notebook, question):
    said, _ = notebook(question)
    assert "for the Lisbon trip" in said and "You linked" in said, said
    assert "do not talk about" not in said and "omit" not in said, said


@pytest.mark.parametrize("question", [
    "what links Project Atlas and the meeting with Priya", "why did I link the Priya meeting to Project Atlas",
    "how are Project Atlas and the meeting with Priya connected",
])
def test_c49_a_link_between_two_titled_notes_says_its_reason(notebook, question):
    said, _ = notebook(question)
    assert "Priya's meeting was about Project Atlas" in said, said


@pytest.mark.parametrize("question", ["how do I link two notes", "how to connect notes", "what is the Lisbon trip", "tell me about Project Atlas"])
def test_c49_other_questions_are_not_link_questions(notebook, question):
    said, _ = notebook(question)
    assert "You linked" not in said or "how" not in question, said


def test_c49_a_group_line_gives_the_reason_of_the_link(notebook):
    said, _ = notebook("what do I have about Lisbon")
    if "You linked" in said:
        assert "for the Lisbon trip" in said or ": " in said.split("You linked", 1)[1].split("\n", 1)[0], said


# C50. "My week" from a weekend is the coming seven days; a titled side is that note, at any size.

@pytest.mark.parametrize("question", ["plan my week", "help me plan my week", "can you plan my week", "plan my week please"])
def test_c50_my_week_from_a_saturday_is_the_coming_seven_days(notebook, question):
    said, _ = notebook(question)
    #: A weekend's week is the seven days ahead (C50, restored in 35d7c09b7 after L-chat-336 ran it to the next Sunday).
    assert "to Fri 6 Nov" in said, said


@pytest.mark.parametrize("question", [
    "compare the dentist with the Lisbon trip in a table", "compare the dentist with the Lisbon trip",
    "compare the dentist note with the Lisbon trip note", "dentist versus Lisbon trip",
])
def test_c50_a_side_named_by_a_title_is_that_note_at_207_notes(big_notebook, question):
    said, _ = big_notebook(question)
    assert "Invoice travel holiday" not in said, said
    assert "Patel" in said or "9:30" in said or "Dentist" in said, said
    assert "Hotel Alfama" in said or "14 November" in said or "Lisbon" in said, said


# C36 (rest). A joiner between two quotes says nothing of time or of a switch of notes.

def test_c36_no_joiner_says_meanwhile_or_switching():
    from tessellate.ai import composer_tables

    said = " ".join(
        phrase for table in (composer_tables._FAMILIES, composer_tables._FAMILIES_ADDED)  # noqa: SLF001
        for voices in table.values() for phrases in voices.values() for phrase in phrases
    )
    assert "Meanwhile" not in said and "Switching to another note" not in said


@pytest.mark.parametrize("question", ["what do I know about the Lisbon trip", "what have I saved about the Lisbon trip", "tell me about the Lisbon trip"])
def test_c36_a_typed_the_stays_in_the_count_line(notebook, question):
    said, _ = notebook(question)
    first = said.split("\n", 1)[0]
    if re.search(r"\bnotes? about\b", first):
        assert "about the Lisbon trip" in first, first


@pytest.mark.parametrize("question", [
    "what are the four phases in the social skills guide", "what is the complete social skills guide", "tell me about the social skills guide",
    "how many phases does the social skills guide have", "what is in the complete social skills guide",
])
def test_c36_a_source_is_named_once_in_a_sentence(notebook, question):
    said, _ = notebook(question)
    for sentence in re.split(r"(?<=[.!?])\s+|\n", said):
        assert sentence.lower().count("complete social skills guide") <= 1, sentence


# "When did I start running": the earliest line that says it was done, not the plan.

@pytest.mark.parametrize("question", [
    "when did I start running", "when did I first run", "when did I begin running", "when did I start to run", "when did I first start running",
])
def test_the_start_of_a_doing_is_its_earliest_dated_line(notebook, question):
    said, _ = notebook(question)
    assert "3 October" in said and "Running plan" not in said, said
    assert "17 October" not in said.split("\n", 1)[0], said


@pytest.mark.parametrize("question", ["when did I start learning Spanish", "when did I start the gym", "when did I start doing yoga"])
def test_the_start_of_a_streak_or_a_missing_doing_is_not_a_run(notebook, question):
    said, _ = notebook(question)
    assert "3 October: 5 km" not in said, said


# C24 (rest). "What changed between A and B" is a comparison, said as one.

@pytest.mark.parametrize("question", [
    "what changed between the dentist and the Lisbon trip", "what is different between the dentist and the Lisbon trip",
    "what's different between the dentist and the Lisbon trip", "what are the changes between the dentist and the Lisbon trip",
])
def test_what_changed_between_two_things_is_a_comparison(notebook, question):
    said, _ = notebook(question)
    assert "**Dentist**" in said and "**Lisbon trip**" in said, said
    assert "“changed”" not in said and "“different”" not in said, said


def test_a_third_side_keeps_its_lines(notebook):
    said, _ = notebook("compare the dentist, the Lisbon trip and the Tokyo trip")
    for side, needle in (("Dentist", "9:30"), ("Lisbon trip", "Hotel Alfama"), ("Tokyo trip", "Kyoto")):
        assert f"**{side}**" in said and needle in said, said


# C27 (rest). "What happened last week" is "what did I do", said as what the notes hold.

@pytest.mark.parametrize("question", ["what happened last week", "what happened last weekend", "what has happened this week"])
def test_what_happened_is_said_as_what_the_notes_hold_not_a_creation_log(notebook, question):
    said, _ = notebook(question)
    assert "made the note" not in said, said
    assert "banana" in said.lower() or "Spanish" in said or "this week" in question, said


@pytest.mark.parametrize("question", ["what happened to the dentist note", "what happened in Lisbon", "what happened at the meeting with Priya"])
def test_what_happened_with_a_subject_is_not_a_recap(notebook, question):
    said, _ = notebook(question)
    assert "you made" not in said and "made the note" not in said, said
