"""A waiting note's one-tap choices are one list for the saved line and the toast (L-general-614):
the toast, all a quick capture shows, offered only "Choose category"."""

from __future__ import annotations

from tests._objmove_node import needs_node, run

STUBS = """
const moved = []; globalThis.moveNotesToCategory = async (ids, name) => { moved.push([ids, name]); return true; };
const prefs = []; globalThis.setPreference = async (key, value) => prefs.push([key, value]);
globalThis.prefsCache = { sensitive_filing: { Finance: "Money" } };
const status = { id: 7, suggestions: ["Health & Fitness", "Money", "Work", "Home"],
  suggestion_reasons: { "Health & Fitness": "It mentions dentist." },
  held_sensitive: { topic: "Health", offer: "Health & Fitness" }, proposal: { name: "Dental", why: "A topic of its own." } };
"""


@needs_node
def test_the_choices_are_the_suggestions_then_the_rule_then_the_new_category():
    out = run(["capture-save.js"], STUBS + """
    const choices = filingChoices(status);
    __out(choices.map((c) => [c.icon, c.label, c.title, c.done]));
    """)
    assert [row[1] for row in out] == ["Health & Fitness", "Money", "Work", "File Health notes into Health & Fitness from now on", "New: Dental"]
    assert out[0][2] == "File it under Health & Fitness. It mentions dentist." and out[1][2] == "File it under Money"
    assert out[0][3] == "Filed by you under “Health & Fitness”."
    assert out[4][0] == "ph:folder-plus" and "A topic of its own." in out[4][2]


@needs_node
def test_a_choice_files_the_note_and_the_rule_keeps_the_other_rules():
    out = run(["capture-save.js"], STUBS + """
    const choices = filingChoices(status);
    (async () => {
      const first = await choices[0].run();
      const rule = await choices[3].run();
      __out({ first, rule, moved, prefs });
    })();
    """)
    assert out["first"] is True and out["rule"] is True
    assert out["moved"] == [[[7], "Health & Fitness"], [[7], "Health & Fitness"]]
    assert out["prefs"] == [["sensitive_filing", {"Finance": "Money", "Health": "Health & Fitness"}]]


@needs_node
def test_a_note_with_nothing_to_offer_has_no_choices():
    out = run(["capture-save.js"], STUBS + "__out(filingChoices({ id: 1 }));")
    assert out == []
