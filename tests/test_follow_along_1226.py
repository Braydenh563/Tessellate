"""Follow along: a note's numbered steps one at a time. follow-along.js splits the text (run in node, as shipped);
the times, amounts and things used are the recogniser's (ai/recognise_steps.py), behind `POST /utilities/steps`; the
page itself was driven at 1440, 1280 touch and 390."""

import json
import shutil
import subprocess

import pytest

from tessellate.ai import recognise_steps
from tessellate.api import routes_utilities
from tests._app_js import JS_DIR
from tests._clock import least_cpu

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

RECIPE = """# Slow focaccia

Serves 4

## Ingredients

- 500g strong flour
- 1 1/2 tsp salt

## Method

1. Mix it. Leave for twenty minutes.
   Wet your hands.

   - fold
   - turn
2. Prove for 1 hour 30 minutes.

```
3. not a step
```

3. Bake for 25-30 minutes.

- not needed, a remark after
"""


def run(expression: str):
    script = (
        "const window = globalThis;\nconst ensureModule = { follow: {} }, document = { addEventListener() {} };\n"
        "const stripFrontmatter = (t) => t.replace(/^---\\n[\\s\\S]*?\\n---\\n/, '');\n"
        + (JS_DIR / "markdown.js").read_text(encoding="utf-8").split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]
        + (JS_DIR / "follow-along.js").read_text(encoding="utf-8")
        + f"\nconst F = ensureModule.follow.open; console.log(JSON.stringify({expression}));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@node
def test_a_recipe_is_read_as_what_you_need_then_its_steps():
    plan = run(f"F.read({json.dumps(RECIPE)})")
    assert [s["text"].split("\n")[0] for s in plan["steps"]] == [
        "Mix it. Leave for twenty minutes.",
        "Prove for 1 hour 30 minutes.",
        "Bake for 25-30 minutes.",
    ]
    assert "Wet your hands." in plan["steps"][0]["text"] and "- turn" in plan["steps"][0]["text"]
    assert [n["text"] for n in plan["needs"]] == ["500g strong flour", "1 1/2 tsp salt"]
    assert recognise_steps.serves(RECIPE) == {"word": "Serves", "n": 4}
    assert plan["steps"][0]["heading"] == "Method"


@node
def test_a_checklist_is_followed_when_nothing_is_numbered():
    plan = run("F.read('Before\\n\\n- passport\\n\\n- [x] Pack\\n- [ ] Lock up\\n')")
    assert [(s["text"], s["done"]) for s in plan["steps"]] == [("Pack", True), ("Lock up", False)]
    assert [n["text"] for n in plan["needs"]] == ["passport"]
    assert run("F.read('Just words. 1. not a list')") == {"steps": [], "needs": []}
    assert recognise_steps.serves("Just words. 1. not a list") is None


@pytest.mark.parametrize(
    ("text", "seconds"),
    [
        ("Leave it for twenty minutes", [1200]),
        ("Rest 10 to 15 minutes", [600]),
        ("Rest 10-15 mins, then 90 seconds", [600, 90]),
        ("Prove for 1 hour 30 minutes", [5400]),
        ("an hour and a half", [5400]),
        ("1½ hours or 1 1/2 hours", [5400]),
        ("half an hour", [1800]),
        ("a 25-minute walk", [1500]),
        ("forty-five minutes", [2700]),
        ("Rest 1/2 hour", [1800]),
        ("Stir every 10 minutes", []),
        ("Stir every 10-15 minutes", []),
        ("Turn every 2 to 3 minutes for half an hour", [1800]),
        ("I made it 2 hours ago", []),
        ("Wait a second", []),
        ("Heat to 220C for the 12 people", []),
        ("Bake at 200 for 0 minutes", []),
    ],
)
def test_the_times_in_a_step(text, seconds):
    assert recognise_steps.times(text) == seconds


@pytest.mark.parametrize(
    ("text", "by", "out"),
    [
        ("500g flour", 1.5, "750g flour"),
        ("1 1/2 tsp salt", 2, "3 tsp salt"),
        ("½ onion", 3, "1½ onion"),
        ("2-3 cloves garlic", 2, "4-6 cloves garlic"),
        ("Olive oil, 60 ml", 0.5, "Olive oil, 30 ml"),
        ("1 egg", 0.5, "½ egg"),
        ("1.5 to 2 kg lamb", 2, "3 to 4 kg lamb"),
        ("00 flour, 500g", 2, "00 flour, 1000g"),
        ("1,000 g flour", 1.5, "1500 g flour"),
        ("1,5 kg potatoes", 2, "3 kg potatoes"),
        ("2 x 400g tins", 2, "4 x 400g tins"),
        ("A 10 to 12 cm piece of ginger", 2, "A 10 to 12 cm piece of ginger"),
        ("7g yeast", 1 / 3, "2⅓g yeast"),
        ("23cm tin", 2, "23cm tin"),
        ("180°C oven", 2, "180°C oven"),
        ("Salt", 2, "Salt"),
        ("500g flour", 1, "500g flour"),
    ],
)
def test_an_amount_for_more_or_fewer(text, by, out):
    assert recognise_steps.scaled(text, by) == out


#: One text per way the three counts once parted: nested steps, both fences, one never closed, frontmatter.
COUNTED = {
    "1. Mix\n2. Prove\n\n```\n3. code\n```\n\n3) Bake\n": 3,
    "1. a\n   1. x\n   2. y\n2. b\n3. c\n": 3,
    "1. a\n2. b\n\n~~~\n3. code\n~~~\n": 2,
    "1. a\n2. b\n\n```\n3. never closed\n": 2,
    "---\ntype: recipe\n---\n\n1. a\n2. b\n": 2,
}


@pytest.mark.parametrize("text", COUNTED)
def test_a_clipped_row_carries_the_count_of_its_steps(client, text):
    made = client.post("/entries", json={"content": text.replace("1. a", "1. a " + "word " * 40).replace("Mix", "Mix " + "word " * 40), "defer_filing": True})
    row = next(r for r in client.get("/entries?preview=60").json() if r["id"] == made.json()["id"])
    assert row["content_truncated"] and row["step_count"] == COUNTED[text]
    whole = next(r for r in client.get("/entries").json() if r["id"] == made.json()["id"])
    assert whole["step_count"] is None


@node
def test_the_card_and_the_page_count_steps_as_the_server_does():
    source = (JS_DIR / "note-cards-late.js").read_text(encoding="utf-8")
    start = source.index("noteIsMeeting.steps =")
    body = source[start : source.index("\n};\n", start) + 4]
    counted = run(f"((noteIsMeeting) => {{ {body}\n return {json.dumps(list(COUNTED))}.map((content) => ["
                  "noteIsMeeting.steps({ content }), F.read(content).steps.length]); })({})")
    assert counted == [[n, n] for n in COUNTED.values()]
    ticks = "- [ ] a\n- [x] b"
    assert run(f"((noteIsMeeting) => {{ {body}\n const content = {json.dumps(ticks)}; return [noteIsMeeting.steps({{ content }}),"
               "noteIsMeeting.steps({ content }, false), noteIsMeeting.steps({ content: '', step_count: 7 })]; })({})") == [2, 0, 7]


def test_a_private_notes_words_are_never_kept_on_the_device():
    """What is stored is a place, ticks and a number; a private note's timer is named by its step alone."""
    source = (JS_DIR / "follow-along.js").read_text(encoding="utf-8")
    assert "places.keep(key, { of: steps.length, at: state.at, got: [...state.got], n: state.n })" in source
    assert "thing.is_private ? `Step ${n}`" in source


@node
def test_a_heading_with_no_blank_line_before_it_is_not_part_of_the_last_ingredient():
    for heading in ("Method", "**Method**", "To finish:", "method:"):
        plan = run(f"F.read({json.dumps(f'Ingredients{chr(10)}- 55 g butter{chr(10)}- 1 egg{chr(10)}{heading}{chr(10)}1. Rub.{chr(10)}2. Bake.')})")
        assert [need["text"] for need in plan["needs"]] == ["55 g butter", "1 egg"], heading
        assert plan["needs"][0]["heading"] == "Ingredients"
    kept = run(r"F.read('1. Mix it.\nLeave it: an hour is best.\n2. Bake.')")
    assert kept["steps"][0]["text"] == "Mix it.\nLeave it: an hour is best.", "a line of the step stays with it"


NEEDS = ["225 g self raising flour", "55 g butter, softened", "150ml milk", "2 eggs", "100g icing sugar", "50g caster sugar",
         "2 cloves of garlic", "salt and pepper", "butter for greasing", "1 baking tray", "3 tomatoes (ripe)"]


@pytest.mark.parametrize("step, used", [
    ("Rub the butter into the flour for 3 mins.", [NEEDS[0], NEEDS[1], NEEDS[8]]),
    ("Add the milk and one egg, then chill.", [NEEDS[2], NEEDS[3]]),
    ("Dust with icing sugar.", [NEEDS[4]]),
    ("Stir in the sugar.", [NEEDS[4], NEEDS[5]]),
    ("Season with pepper. Add a tomato and the garlic.", [NEEDS[6], NEEDS[7], NEEDS[10]]),
    ("Keep baking until golden, then cool.", []),
])
def test_a_step_says_which_of_the_things_it_uses(step, used):
    assert [NEEDS[i] for i in recognise_steps.uses(NEEDS, [step])[0]] == used


def test_a_finished_timer_waits_on_its_step_until_it_is_pressed():
    """A toast of six seconds was all that said it: the button reads "2 min is up", the foot names the step, and the
    chime comes again, for a minute."""
    page = (JS_DIR / "follow-along.js").read_text(encoding="utf-8")
    clocks = (JS_DIR / "utility-tools.js").read_text(encoding="utf-8")
    kept = clocks[clocks.index("utilityOps.done.unshift("):]
    assert "from: clock.from" in kept[:kept.index("\n")], "a finished timer keeps what started it"
    assert "ph:bell-ringing ${label} is up" in page and "time is up" in page
    ring = page[page.index("function ringAgain"):page.index("const timersOf")]
    assert "clock.rang <= RING_FOR" in ring and "utilityOps.soundOn()" in ring


def test_follow_along_is_found_by_what_it_is_for():
    rows = (JS_DIR / "app-features.js").read_text(encoding="utf-8").split("paletteCommands.everyday")[1]
    row = next(line for line in rows.splitlines() if "Follow along" in line)
    assert all(word in row for word in ("cook", "recipe", "step", "repair")) and "ensureModule.follow()" in row


@pytest.mark.parametrize("text, seconds", [
    ("Rest for a quarter of an hour.", [900]), ("Bake three quarters of an hour.", [2700]), ("1 hour and a quarter", [4500]),
    ("A quarter hour", [900]), ("Roast 1¼ hours", [4500]), ("Slow cook 2h 30m", [9000]), ("1hr30 in all", [5400]), ("¾ hour", [2700]),
])
def test_quarters_and_short_hours_are_whole_times(text, seconds):
    assert recognise_steps.times(text) == seconds


@pytest.mark.parametrize("text, out", [
    ("8 oz/225g flour", "16 oz/450g flour"), ("225g/8oz flour", "450g/16oz flour"), ("500g (1lb 2oz) mince", "1000g (2lb 4oz) mince"),
    ("150ml/5fl oz milk", "300ml/10fl oz milk"), ("1 tin (400g) tomatoes", "2 tin (400g) tomatoes"),
    ("200g chicken, in 30g pieces", "400g chicken, in 30g pieces"), ("1 1/2 cups (350 ml) milk", "3 cups (700 ml) milk"),
    ("5W-30 oil, 4 bottles", "5W-30 oil, 4 bottles"), ("12V battery", "12V battery"), ("2nd batch", "2nd batch"),
])
def test_both_ways_of_saying_an_amount_are_worked_out_and_a_rating_is_not(text, out):
    assert recognise_steps.scaled(text, 2) == out


@node
def test_a_colon_line_stays_in_its_step_and_numbered_ingredients_are_needs():
    kept = run(r"F.read('1. Make the sauce:\nStir.\nWhen thick:\n2. Serve.')")
    assert kept["steps"][0]["text"].endswith("When thick:") and kept["steps"][1]["heading"] == ""
    plan = run(r"F.read('1. 225g flour\n2. 2 eggs\n\nMethod\n1. Mix.\n2. Bake.')")
    assert [need["text"] for need in plan["needs"]] == ["225g flour", "2 eggs"]
    assert [step["text"] for step in plan["steps"]] == ["Mix.", "Bake."]


def test_the_apps_lock_closes_the_page_of_steps():
    """Emptied behind the lock and never closed, it left a blank card, its chime and a lit screen."""
    page = (JS_DIR / "follow-along.js").read_text(encoding="utf-8")
    shell = (JS_DIR / "app.js").read_text(encoding="utf-8")
    purge = shell[shell.index("function purgeLockedContent"):shell.index("async function lockNow")]
    assert 'new Event("notebook-purged")' in purge and '"notebook-purged"' in page


@pytest.mark.parametrize("text, seconds", [
    ("Bake 1 1/4 hours", [4500]), ("Roast 2 1/4 hrs", [8100]), ("Simmer 1 3/4 hours", [6300]), ("Rest 3/4 of an hour", [2700]),
    ("Rest 1/4 of an hour", [900]), ("1 and 3/4 hours", [6300]),
])
def test_a_typed_quarter_is_part_of_its_hours(text, seconds):
    assert recognise_steps.times(text) == seconds


@pytest.mark.parametrize("text, seconds", [
    ("Bake for 2h", [7200]), ("Leave for 30m", [1800]), ("Microwave for about 90s", [90]), ("Wait another 45m, stirring", [2700]),
    ("Cook for 30-40m", [1800]), ("Simmer for 2m 30s", [150]), ("Walk 30m to the gate", []), ("Run it 90s style", []),
    ("Feed for 5m of cable", []), ("Bring 2 M bolts for 5M", []),
    ("Boil 1 minute 30 seconds", [90]), ("Boil for 1 min and 30 secs", [90]), ("1 hour 2 minutes 5 seconds", [3725]),
    ("Rest 1 hour 2 people can do it", [3600]), ("1hr30 in all", [5400]),
    ("Rest 5 minutes, 10 minutes if cold", [300, 600]), ("Stir every 1 minute 30 seconds", []),
])
def test_short_units_need_a_lead_and_minutes_with_seconds_are_one_timer(text, seconds):
    assert recognise_steps.times(text) == seconds


@pytest.mark.parametrize("text, out", [
    ("100g-150g sugar", "200g-300g sugar"), ("1-1½ tbsp oil", "2-3 tbsp oil"), ("1 - 1 1/2 tsp salt", "2 - 3 tsp salt"),
    ("½-¾ tsp chilli", "1-1½ tsp chilli"), ("1/2 to 3/4 cup milk", "1 to 1½ cup milk"), ("Sugar, 100g to 150g", "Sugar, 200g to 300g"),
    ("1-1/2 cups flour", "3 cups flour"), ("10cm to 12cm ginger", "10cm to 12cm ginger"),
    ("two 400g tins tomatoes", "four 400g tins tomatoes"), ("Three eggs", "Six eggs"), ("eight 1 litre bottles", "16 1 litre bottles"),
    ("Two-inch piece of ginger", "Two-inch piece of ginger"),
])
def test_a_range_is_scaled_at_both_ends_and_a_count_in_words_is_a_count(text, out):
    assert recognise_steps.scaled(text, 2) == out


@node
def test_a_second_parts_ingredients_are_listed_and_a_remark_is_not():
    text = ("## Pasta\n\n- 200g pasta\n\n## Method\n\n1. Boil it.\n- salt the water well\n2. Drain.\n\n"
            "## Sauce\n\n- 2 tomatoes\n\n1. Simmer the tomato.\n2. Toss.\n\n## Notes\n\n- keeps a day\n")
    plan = run(f"F.read({json.dumps(text)})")
    assert [need["text"] for need in plan["needs"]] == ["200g pasta", "2 tomatoes"]
    assert [need["heading"] for need in plan["needs"]] == ["Pasta", "Sauce"]
    assert len(plan["steps"]) == 4


def test_the_whole_reading_is_each_need_for_the_number_served():
    text = "Serves 4\n\n1. Add 200g flour and leave for 20 minutes.\n2. Bake."
    got = recognise_steps.reading(text, ["Add 200g flour and leave for 20 minutes.", "Bake."], ["500g flour\n  sifted", "2 eggs"], 8)
    assert got == {
        "serves": {"word": "Serves", "n": 4},
        "times": [[1200], []],
        "uses": [[0], []],
        "measured": [True, False],
        "rows": ["1000g flour sifted", "4 eggs"],
        "names": ["1000g flour", "4 eggs"],
    }
    assert recognise_steps.reading(text, [], ["500g flour"], None)["rows"] == ["500g flour"]
    assert recognise_steps.reading(text, [], [], 8)["serves"] is None, "nothing listed, nothing to scale"


@pytest.mark.parametrize("unit", ["1 ", "1", "1,000", "for 1m ", "225g ", "(", " \n", "an hour and ", "cup "])
def test_a_long_odd_line_is_read_quickly(unit):
    line = (unit * 4000)[:4000]
    took, _ = least_cpu(lambda: recognise_steps.reading(line, [line], [line, "100g " + line], 3), under=1)
    assert took.took < 1


def test_the_route_answers_and_keeps_none_of_the_words(client, caplog):
    body = {"text": "Serves 2\nsecretword", "steps": ["Simmer the secretword for 5 minutes."], "needs": ["1 secretword"], "n": 4}
    with caplog.at_level("DEBUG"):
        got = client.post("/utilities/steps", json=body)
        refused = client.post("/utilities/steps", json={**body, "n": 500})
    assert got.json()["times"] == [[300]] and got.json()["rows"] == ["2 secretword"]
    assert refused.status_code == 422 and "secretword" not in refused.text
    assert "secretword" not in caplog.text


@pytest.mark.parametrize("change", [
    {"steps": ["a"] * 201}, {"needs": ["a"] * 201}, {"steps": ["a" * 4001]}, {"needs": ["a" * 4001]},
    {"text": "a" * 100_001}, {"n": 0}, {"n": 100}, {"steps": "1. a"},
])
def test_the_route_refuses_what_is_past_its_caps(client, change):
    got = client.post("/utilities/steps", json={"steps": ["a"], **change})
    assert got.status_code == 422


def test_the_route_needs_a_session(client):
    client.post("/auth/setup", json={"password": "first-pass"})
    got = client.post("/utilities/steps", json={"steps": ["a"]})
    assert got.status_code == 401


def test_the_page_cuts_to_the_routes_caps():
    source = (JS_DIR / "follow-along.js").read_text(encoding="utf-8")
    for name, size in (("STEPS_MAX", routes_utilities.STEPS_MAX), ("STEP_CHARS", routes_utilities.STEP_CHARS),
                       ("TEXT_CHARS", routes_utilities.STEPS_TEXT_CHARS)):
        assert f"const {name} = {size};" in source
