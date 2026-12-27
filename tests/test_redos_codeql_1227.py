"""CodeQL's first whole run (2026-12-27): 20 lines flagged "polynomial regular expression".
Each reader is fed the string CodeQL named at 20,000 and 40,000 repeats, and twice the text
may cost about twice the time, never the square."""

from __future__ import annotations

import pytest

from tessellate.ai import promises_guess, promises_read, query_read, set_summary, told_facts, two_acts
from tessellate.core import citations, docrefs
from tessellate.entry import link_wording, meeting_page, meetings, people_names
from tests._clock import least_cpu

N = 20_000
#: Twice the length may take three times as long, and this much more: below it the clock reads noise.
NOISE_S = 0.05


def _tabs(lead: str = "", unit: str = "\t", tail: str = ""):
    return lambda n: lead + unit * n + tail


CASES = {
    "people.SURNAME_NEXT": (lambda s: people_names.SURNAME_NEXT.match(s, 0), _tabs()),
    "meetings._is_placeholder": (meetings._is_placeholder, _tabs()),
    "meetings._HEADING tabs": (meetings._HEADING.match, _tabs("#", tail="a\nx")),
    "meetings._HEADING tab pairs": (meetings._HEADING.match, _tabs("#\t", "\t\t", "\n\n")),
    "meeting_page heading": (meeting_page._POINT_HEADING.match, _tabs("###\t", "\t\t")),
    "meetings.heading_words": (meetings.heading_words, _tabs("a", "\t#", "x")),
    "meeting_page heading a": (meeting_page._POINT_HEADING.match, _tabs("###\ta", "\t\t", "\n\n")),
    'link_wording [["': (lambda s: link_wording._WIKI.sub("", s), _tabs(unit='[["')),
    'link_wording [["#': (lambda s: link_wording._WIKI.sub("", s), _tabs(unit='[["#')),
    "docrefs tabs": (lambda s: docrefs._masked([s]), _tabs()),
    "citations properties": (citations._unnamed, _tabs(unit="---\na")),
    "citations list zeros": (lambda s: citations.list_at(["## References", s]), _tabs(unit="0")),
    "citations definition": (citations._DEFINITION.match, _tabs("[@!]:", tail="\n\n")),
    "two_acts tabs": (two_acts._SAME_VERB.match, _tabs("pin")),
    "two_acts pin my": (two_acts._SAME_VERB.match, _tabs("pin\tmy\t")),
    "told_facts apostrophes": (told_facts._names_a_thing, _tabs("a", "'", "\n\n")),
    "told_facts tabs": (told_facts._names_what_is_held, _tabs()),
    "set_summary recap": (set_summary._ask, _tabs("recap\t", "\t\t")),
    "set_summary recap a": (set_summary._ask, _tabs("recap\ta", "\t\t", "a\n")),
    "query_read commas": (query_read.plain, _tabs(unit=",", tail="a")),
    "query_read comma stops": (query_read.plain, _tabs("a", ",.", "a")),
    "promises_read give back": (lambda s: promises_read._thing("give back", "give back", s, "Nell"), _tabs(" to ", " so ", "\n\n")),
    "promises_read where": (lambda s: promises_read._WHERE.sub("", s), _tabs(unit=" in ", tail="\n\n")),
    "promises_read clause": (promises_read._bare, _tabs()),
    "promises_read ask": (lambda s: promises_read._bare(s, "ask"), _tabs()),
    "promises_read names": (promises_read.names_in, _tabs()),
    "promises_read kind": (lambda s: promises_read._names_a_kind("", "Friday", s), _tabs()),
    "citations heading": (citations._HEADING.match, _tabs("# references", tail="x")),
    "docrefs item": (docrefs._ITEM.match, _tabs()),
    "docrefs citation marks": (lambda s: docrefs._WORD_STEPS[1][0].sub("", s), _tabs(unit="[@")),
    "docrefs footnote marks": (lambda s: docrefs._WORD_STEPS[1][0].sub("", s), _tabs(unit="[^")),
    "docrefs closing hashes": (docrefs._unclosed, _tabs("a", tail="x")),
    "told_facts tail": (told_facts._untailed, _tabs(tail="x")),
    "told_facts stated": (told_facts._STATED.match, _tabs("code is a", "!", "x")),
    "told_facts stated now": (told_facts._STATED.match, _tabs("x:", "now ", "\n\n")),
    "promises_guess slashes": (lambda s: promises_guess._flat(s, False), _tabs(unit="/")),
}


@pytest.mark.parametrize("name", CASES)
def test_twice_the_text_is_about_twice_the_time(name):
    read, make = CASES[name]
    short, long = make(N), make(2 * N)
    once, _ = least_cpu(lambda: read(short), NOISE_S)
    assert once.took < 1.0, f"{name}: {once.took:.2f} s on {N} repeats. {once.why}"
    twice, _ = least_cpu(lambda: read(long), 3 * once.took + NOISE_S)
    assert twice.took < 3 * once.took + NOISE_S, f"{name}: {once.took:.3f} s, then {twice.took:.3f} s. {twice.why}"


@pytest.mark.parametrize(
    "line, words",
    [
        ("## Action items", "Action items"),
        ("#  Notes  ##  ", "Notes"),
        ("# ##", "#"),
        ("# Learning C#", "Learning C"),
        ("#   ", " "),
        ("# \t\t", "\t"),
        ("# ", None),
        ("#Notes", None),
    ],
)
def test_headings_read_as_before(line, words):
    found = meetings._HEADING.match(line)
    assert (meetings.heading_words(found.group(2)) if found else None) == words


def test_the_other_readings_did_not_change():
    assert [b["name"] for b in meeting_page._note_blocks(["###  Cabinet  ###", "###   ", "one"])[1]] == ["Cabinet"]
    assert link_wording._WIKI.sub(lambda m: m.group(1), "see [[Boiler|the boiler]] and [[Trip#day 2]]") == "see Boiler and Trip"
    assert citations._DEFINITION.match("[@a1]: A book.").group(1) == "a1"
    assert citations._defined_as("[@a1]:  A book. ") == "A book. "
    assert citations._defined_as("[@a1]:   ") == ""
    assert two_acts.split("Pin the dentist note and the boiler note") == ("Pin the dentist note", "Pin the boiler note")
    assert set_summary._ask("Recap of my baking tag, please?!")["what"] == "my baking tag"
    assert set_summary._ask("overview of notes tagged running")["what"] == "notes tagged running"
    assert set_summary._ask("recap ???") is None
    assert query_read.plain("Notes about cake., and pie...") == "notes about cake , and pie"
    assert promises_read.names_in("Nell, Rowan and Sam") == ["Nell", "Rowan", "Sam"]
    assert promises_read.names_in("mum & dad") == ["mum", "dad"]
    assert promises_read._bare("the form (the blue one) because it is due") == "the form"
    assert promises_read._bare("the form so that she can sign") == "the form"
    assert promises_read._thing("give back", "give back", "the drill for the shelves", "Nell") == "Give back the drill"
    assert told_facts._names_a_thing("Nell's car's colour")
    assert told_facts._untailed("on Fridays ,  from now on") == "on Fridays"
    assert told_facts._untailed("on Fridays now and then") == "on Fridays now and then"
    assert told_facts._unstopped(told_facts._STATED.match("The code is 4417!!")["value"]) == "4417"
    assert docrefs._unclosed("Plan ##  ") == "Plan"
    assert docrefs._unclosed("Learning C#") == "Learning C#"
    assert meetings._SPOKEN.findall("Nell:  I will post it\nRowan:\t\t") == [("Nell", "I will post it"), ("Rowan", "\t")]
