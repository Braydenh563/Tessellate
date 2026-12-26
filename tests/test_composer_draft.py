"""The writing drafts with no model (L-chat-8402): parts of the ask are used, grammar holds, notebook acts are left alone."""

from __future__ import annotations

import contextlib
import datetime
import io
import re
import sys
import types

import pytest

from tessellate.ai.composer_draft import draft
from tessellate.ai.composer_draft_verse import syllables, tables
from tessellate.ai.composer_request import read

TODAY = datetime.date(2026, 12, 26)


def _draft(words: str, seed: str = "chat") -> str | None:
    return draft(read(words, seed), TODAY)


#: (the ask, what the answer has to say)
CASES = [
    ("write an email to my boss asking for friday off", ["**Subject:**", "I'd like to take Friday off", "[boss's name]"]),
    ("asking my boss for friday off", ["Friday off"]),
    ("email landlord broken heater", ["the heater is broken", "[landlord's name]"]),
    ("wrtie an emial to my lanlord about the broken heater", ["the heater is broken"]),
    ("write a sick day email, i have the flu", ["I've got the flu"]),
    ("write a resignation letter with two weeks notice", ["two weeks' notice"]),
    ("write a complaint email about the noise from next door", ["the noise from next door"]),
    ("write an apology to my friend Sam for missing the party", ["Hi Sam", "sorry for missing the party"]),
    ("write a thank you note to my teacher for all her help", ["all your help"]),
    ("write an invitation to my birthday party on saturday at 3pm", ["my birthday party", "Saturday, 3pm"]),
    ("write a congratulations message to Priya on getting the job", ["Hi Priya", "Congratulations on getting the job"]),
    ("birthday message for mum", ["Hi Mum", "Happy birthday"]),
    ("write a condolence message to Alex for the loss of their dog", ["Hi Alex", "your dog"]),
    ("write a cover letter for a barista role at Seven Seeds", ["barista role at Seven Seeds", "Dear hiring manager"]),
    ("ask my professor for an extension on the history essay because i was sick", ["history essay", "because I was sick"]),
    ("write an email asking for a refund for a toaster because it stopped working", ["toaster", "it stopped working"]),
    ("write a payment reminder to Jo, $45 for tickets", ["Hi Jo", "$45", "tickets"]),
    ("write an email saying no to the wedding invite", ["say no to the wedding"]),
    ("write a meeting request to discuss the budget next tuesday at 2pm", ["the budget", "next Tuesday at 2pm"]),
    ("write a follow up email after an interview for a graphic designer role", ["graphic designer role."]),
    ("text mum i'll be late", ["Hi Mum,\n\nI'll be late."]),
    ("ask my manager if i can work from home on fridays", ["whether I can work from home on Fridays"]),
    ("message Dan asking if he can lend me his drill", ["Hi Dan", "you can lend me your drill"]),
    ("write a thank you email to Mr Patel for the interview", ["Dear Mr Patel"]),
    ("packing list for a beach trip to Bali, 5 days", ["Bali, 5 days", "Swimwear", "x 6"]),
    ("plan a 4 day trip to Kyoto", ["4 days in Kyoto", "4, leave"]),
    ("plan a workout week 4 days", ["4 days", "| Sunday | Rest"]),
    ("make a study timetable for 3 exams in 4 weeks", ["27 Dec to 2 Jan", "17 Jan to 23 Jan"]),
    ("study plan for maths, english and physics over 6 weeks", ["Maths, English, Physics |"]),
    ("plan a vegetarian meal plan for the week with a shopping list", ["Shopping list", "| Sunday |"]),
    ("plan a party for Mia's birthday, 20 people", ["Mia's birthday party plan", "20 people"]),
    ("create a chore chart for Ana, Ben and Cal", ["| Dishes | Ana | Ben | Cal |"]),
    ("make a budget table for $3200 a month", ["$3,200", "$640"]),
    ("make me a habit tracker for 4 habits", ["Habit 4"]),
    ("write a meeting agenda about the website launch", ["Main item: website launch"]),
    ("write an essay about social media", ["## Outline: Social media", "needs a local model"]),
    ("write a poem about the sea", ["\n\n"]),
    ("write a song about summer", ["Chorus", "summer"]),
    ("write a story about a dragon who is afraid of fire", ["There was once a dragon who was afraid of fire", "past the fire"]),
    ("write a story about a robot called Pip", ["a robot called Pip", " Pip "]),
    ("tell me a story about two sisters", ["There were once two sisters"]),
    ("give me 5 names for a bakery", ["5. "]),
    ("10 icebreaker questions", ["10. "]),
    ("gift ideas for my dad who likes fishing", ["your dad", "fishing"]),
    ("write a bio for me, i'm a nurse who likes hiking", ["nurse", "hiking"]),
    ("christmas card rhyme for grandma", ["Dear Grandma"]),
    ("can't make it to work tomorrow, write a message to my boss", ["I won't be able to work tomorrow"]),
    ("write a message asking my friend to water my plants", ["Could you please water my plants"]),
    ("write a letter asking for a refund of $80 for a broken kettle", ["$80 for my kettle", "it is broken"]),
    ("write a get well card message for Sam", ["Hi Sam", "unwell"]),
    ("write an email to my gym to cancel my membership", ["cancel my membership"]),
    ("write a wedding speech for my brother", ["brother", "raise your glasses"]),
    ("condolence note to my colleague whose mother died", ["your mother"]),
    ("write an essay about whether school uniforms should be compulsory", ["what you mean by this question"]),
    ("instagram caption for a sunset photo", ["Starring the sunset\n"]),
    ("excel formula to count cells that say yes", ['"Yes"']),
    ("bash command to find large files", ["du -sh"]),
    ("resignation email to my manager, last day 12 march", ["12 March"]),
    ("write a thank you card for grandma for the birthday money", ["Dear Grandma", "Thank you so much for the birthday money"]),
    ("letter to my landlord giving notice that I am moving out", ["written notice", "bond"]),
    ("ask my landlord if i can get a dog", ["**Subject:** Can I get a dog?"]),
    ("write a bio, I am a freelance designer based in Perth who loves cycling", ["designer in Perth. Likes cycling."]),
    ("how do I centre a div in css", ["justify-content: center"]),
    ("write me an email regex", ["```text"]),
    ("excel formula for sumif", ["=SUMIF("]),
    ("write a bash script to back up my documents", ["tar -czf"]),
    ("sql query to join two tables", ["INNER JOIN"]),
]


@pytest.mark.parametrize(("words", "parts"), CASES, ids=[c[0] for c in CASES])
def test_the_parts_of_the_ask_are_used(words: str, parts: list[str]) -> None:
    out = _draft(words)
    assert out, words
    for part in parts:
        assert part in out, out
    assert "None" not in out and "\u2014" not in out and "{s}" not in out and "{name}" not in out.lower()
    if "```" not in out:
        assert "{" not in out and "!" not in out and " a a " not in out


@pytest.mark.parametrize(
    "words",
    [
        "make a note that the bins go out tuesday",
        "create a note called shopping",
        "make flashcards from my notes",
        "add milk to my list",
        "create a reminder for tomorrow",
        "plan my week",
        "write a note about the meeting",
        "give me a summary of my notes",
        "draw a flowchart of my day",
        "i need to sleep",
        "write a java function to reverse a string",
        "write a python script",
        "what is the capital of peru",
    ],
)
def test_notebook_acts_and_what_cannot_be_written_are_left_alone(words: str) -> None:
    assert _draft(words) is None


@pytest.mark.parametrize("theme", sorted(tables()["themes"]))
def test_every_haiku_line_is_five_seven_five(theme: str) -> None:
    bank = tables()["themes"][theme]
    assert [line for line in bank["h5"] if syllables(line) != 5] == []
    assert [line for line in bank["h7"] if syllables(line) != 7] == []


@pytest.mark.parametrize("words", ["haiku about autumn", "haiku about the sea", "haiku about tax", "haiku about spreadsheets", "write a haiku"])
def test_a_written_haiku_scans(words: str) -> None:
    for seed in "abcdef":
        lines = [line.strip() for line in _draft(words, seed).split("\n") if line.strip() and not line.startswith("#")]
        assert [syllables(line) for line in lines] == [5, 7, 5], lines


#: End words that rhyme, checked by ear: spelling alone would call "on" and "gone" different and "good" and "food" the same.
RHYMES = (
    "chair hair there",
    "on gone",
    "bay lay way",
    "grin bin",
    "nine line",
    "ten again",
    "rain again brain drain",
    "day way",
    "deal seal squeal",
    "hat that",
    "cake take awake",
    "one fun",
    "beans means screens",
    "nine fine",
    "snow go glow aglow",
    "bear hair",
    "crewe through too",
    "late plate",
    "train brain again",
    "flair chair",
    "hill skill still",
    "years tears",
    "name same game",
    "know slow below",
    "stroll foal",
    "bread instead said",
    "frame same",
    "back tack",
)


def _rhymes(one: str, other: str) -> bool:
    words = [re.findall(r"[a-z{}]+", line.lower())[-1] for line in (one, other)]
    return words[0] == words[1] or any(all(w in group.split() for w in words) for group in RHYMES)


def test_every_limerick_has_five_lines_and_rhymes() -> None:
    data = tables()
    bank = [*data["general_limericks"], *data["name_limericks"], *[x for group in data["limericks"].values() for x in group]]
    for lines in bank:
        assert len(lines) == 5, lines
        assert _rhymes(lines[0], lines[1].replace("{s}", "x")) and _rhymes(lines[1], lines[4]) and _rhymes(lines[2], lines[3]), lines


def test_an_acrostic_spells_the_word() -> None:
    lines = _draft("acrostic for Emma").split("\n")
    assert "".join(line.lstrip("*")[0] for line in lines) == "EMMA"
    assert len(set(lines)) == 4


@pytest.mark.parametrize(
    "words", ["write a story about Max", "write a story about two cats", "write a story about friendship", "a story about an owl"]
)
def test_stories_are_the_right_length(words: str) -> None:
    for seed in "abcdefgh":
        out = _draft(f"write {words}" if words.startswith("a ") else words, seed)
        assert 120 <= len(out.split()) <= 260, out


def test_two_chats_can_differ_and_one_chat_is_steady() -> None:
    assert _draft("write a poem about rain", "a") == _draft("write a poem about rain", "a")
    assert len({_draft("write a poem about rain", seed) for seed in "abcdefgh"}) > 1


def test_long_text_is_not_echoed_whole() -> None:
    out = _draft("write an email to my boss about " + "very " * 400 + "long things")
    assert len(out) < 800


@pytest.mark.parametrize("entry", [e for e in tables()["code"] if e["lang"] == "python"], ids=lambda e: "-".join(g[0] for g in e["keys"]))
def test_every_python_snippet_runs(entry: dict, tmp_path, monkeypatch) -> None:
    """Each runs as written; the ones that want input or the network are only compiled."""
    compiled = compile(entry["code"], "snippet", "exec")
    if "input(" in entry["code"] or "urlopen" in entry["code"]:
        return
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (tmp_path / "data.json").write_text("[1]", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("one\ntwo\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr("sys.argv", ["snippet"])
    monkeypatch.setitem(sys.modules, "snippet", types.ModuleType("snippet"))
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compiled, {"__name__": "snippet"})  # noqa: S102


@pytest.mark.parametrize(
    "words",
    [
        f"python function to {task}"
        for task in (
            "reverse a string",
            "check for a prime",
            "find the factorial",
            "print fibonacci numbers",
            "check a palindrome",
            "read a file",
            "read a csv file",
            "sort a list",
            "sum a list",
            "count words",
            "fizzbuzz",
            "remove duplicates",
        )
    ],
)
def test_common_python_asks_are_answered(words: str) -> None:
    out = _draft(words)
    assert out.startswith("```python"), words
    assert ("csv.DictReader" in out) == ("csv" in words)
