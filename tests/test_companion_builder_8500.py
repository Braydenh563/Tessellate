"""Source text: the pictures these tests judge are drawn by script in a browser, so they read the files the app loads.

The wider avatar builder (L-general-8500): every part picked draws, says its name and is kept; a Shuffle keeps what was picked; and a few
words become the parts they name. The character files run under node (tests/_figure_harness.js), the builder's words with them."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.api.routes_settings import AvatarStyle

ROOT = Path(__file__).resolve().parents[1]


def run(script: str, tmp_path: Path):
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    words = (ROOT / "frontend" / "js" / "companion-words.js").read_text(encoding="utf-8")
    file = tmp_path / "builder.js"
    file.write_text(f"{words}\n{script}", encoding="utf-8")
    done = subprocess.run([node, str(ROOT / "tests" / "_figure_harness.js"), str(ROOT / "frontend"), "-", str(file)],
                          capture_output=True, text=True, check=False, timeout=120)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


DRAW = """
const K = AvatarKit;
const draw = (style, seed = "Marisol", mode = "figure", size = 64) => { K.st.nameMarkSerial = 0; return K.nameMarkTryOn(style, () => K.drawCharacter(seed, size, mode).html()); };
"""


def test_every_part_draws_something_of_its_own_and_has_a_name(tmp_path: Path):
    got = run(DRAW + """
    const beside = { coat: { kind: "fox" }, bottomtone: { bottoms: "trousers" }, hattone: { hat: "bucket" },
      extratone: { neck: "scarf" }, handtone: { hand: "umbrella" }, sleeves: { outfit: "stripes" }, eyetone: { eyes: "round" } };
    const bare = { outfit: "tee", hair: "none", hat: "none", eyewear: "none", hand: "none", beard: "none", marks: "none", mood: "none", skin: "peach" };
    const out = {};
    for (const [key, label, options] of PROFILE_LOOK_PARTS) {
      if (key === "look") continue;
      const seen = new Map();
      for (const value of options()) {
        const svg = draw({ ...bare, ...beside[key], [key]: value });
        const title = K.nmTitle(value);
        const bad = [];
        if (/NaN|undefined|null/.test(svg)) bad.push("draws " + svg.match(/.{30}(NaN|undefined|null).{10}/)?.[0]);
        if (seen.has(svg)) bad.push("draws as " + seen.get(svg));
        if (!/^(3D|[A-Z])[^A-Z]*( [A-Z][a-z]+)*( \\(.*\\))?$/.test(title)) bad.push("is called " + title);
        if (!/^[a-z]{1,20}$/.test(value)) bad.push("is not a name the server keeps");
        if (bad.length) out[`${key} ${value}`] = bad;
        seen.set(svg, value);
      }
    }
    console.log(JSON.stringify(out));
    """, tmp_path)
    #: The same drawing on purpose: a T-shirt's own bare sleeves, a plain mood, and two names for one resting face.
    allowed = {k: v for k, v in got.items() if all(one.startswith("draws as") for one in v) and k.split()[0] in {"mood", "hair", "eyes", "sleeves"}}
    assert {k: v for k, v in got.items() if k not in allowed} == {}
    assert len(allowed) <= 6, allowed


def test_the_server_keeps_every_part_the_builder_has(tmp_path: Path):
    keys = run("console.log(JSON.stringify(PROFILE_LOOK_PARTS.map(([key]) => key)));", tmp_path)
    assert set(keys) | {"set", "variant"} == set(AvatarStyle.model_fields)


def test_a_shuffle_keeps_what_was_picked_and_what_the_name_says(tmp_path: Path):
    got = run(DRAW + """
    const read = (name, style) => K.nameMarkTryOn(style, () => nameMood(name));
    let picked = { hat: "strawhat", hand: "lamp", outfit: "gown" };
    let thor = { costume: "thor" };
    const looks = new Set();
    let kept = true;
    for (let n = 0; n < 30; n += 1) {
      picked = K.nameMarkShuffled(picked);
      thor = K.nameMarkShuffled(thor);
      const one = read("Marisol", picked);
      const two = read("Marisol", thor);
      kept &&= one.props.includes("strawhat") && one.hand === "lamp" && one.style.outfit === "gown" && two.costume === "thor" && two.props.includes("wingedhelm") && two.style.outfit === "armour";
      looks.add(JSON.stringify(two.style));
    }
    const said = Array.from({ length: 30 }, (_, n) => read("Sleepy panda with a sword", { set: "fresh", variant: n + 1 }));
    console.log(JSON.stringify({ kept, looks: looks.size, panda: said.every((r) => r.animal === "panda" && r.hand === "sword" && r.mood === "sleepy") }));
    """, tmp_path)
    assert got["kept"] and got["panda"], got
    assert got["looks"] >= 20, "a Shuffle in a costume still turns the person inside it"


@pytest.mark.parametrize(
    ("words", "parts"),
    [
        ("Harry Potter", {"costume": "wizardpupil"}),
        ("a Pokémon trainer", {"costume": "monstertrainer"}),
        ("Pikachu", {"kind": "voltling"}),
        ("Zeus with pink hair", {"costume": "zeus", "hairtone": "pink"}),
        ("a fox samurai with a lantern", {"kind": "fox", "costume": "samurai", "hand": "lamp"}),
        ("red panda in a yellow raincoat", {"kind": "redpanda", "outfit": "raincoat", "outfittone": "mustard"}),
        ("blonde girl, green eyes, blue hoodie, sunglasses", {"kind": "person", "look": "feminine", "hairtone": "blond", "eyetone": "green", "outfit": "hoodie", "outfittone": "blue", "eyewear": "shades"}),
        ("robot holding a flower", {"kind": "robot", "hand": "flower"}),
        ("a black cat with round glasses and a red scarf", {"kind": "cat", "coat": "black", "eyewear": "glasses", "neck": "scarf", "extratone": "red"}),
        ("curly hair, freckles and a long beard", {"hair": "curls", "marks": "freckles", "beard": "longbeard"}),
        ("blue fox", {"kind": "fox", "coat": "blue"}),
        ("make the raincoat pink", {"outfit": "raincoat", "outfittone": "pink"}),
        ("I would really love a cat", {"kind": "cat"}),
        ("a frog with a pink umbrella", {"kind": "frog", "hand": "umbrella", "handtone": "pink"}),
        ("a chubby panda in a big hat", {"kind": "panda", "build": "round", "hat": "bucket"}),
        ("quarterly budget", {}),
        ("", {}),
    ],
)
def test_words_become_the_parts_they_name(words: str, parts: dict, tmp_path: Path):
    got = run(f"console.log(JSON.stringify(AvatarKit.nameMarkFromWords({json.dumps(words)})));", tmp_path)
    assert got["style"] == parts, got


@pytest.mark.parametrize(
    ("words", "size"),
    [("a tiny cat", "small"), ("make it bigger", "large"), ("a big red dog", "large"), ("a fox with a big scarf", None), ("a small bag and a hat", None), ("not too big", None),
     ("large ears", None), ("a girl with a big smile", None), ("long big nose", None), ("tiny stars", None), ("medium length hair", None), ("make the ears bigger", None),
     ("a cat and its ears are huge", None), ("a tiny fluffy cat", "small"), ("make it bigger with a hat", "large"), ("a small and cute cat", "small"),
     ("the cat is tiny", "small"), ("a tiny one", "small"), ("make the hat bigger", None), ("a big and red hat", None), ("make it a little bit pink", None),
     ("her hair is long and big", None), ("a cat, big and fluffy", "large"), ("a dog, huge and shaggy", "large"), ("make her very big", "large"),
     ("a cat with big and floppy ears", None), ("make him bigger and a hat", "large"), ("a fox who is small but has a big tail", "small"),
     ("make him a little bigger", "large"), ("a little larger please", "large"), ("just a bit smaller", "small"), ("make him less big", "small"),
     ("slightly less small", "large"), ("my cat is too small", "large"), ("he is too big", "small"), ("not so small, bigger", "large"), ("a little cat", "small"),
     ("the scarf should be smaller", None), ("a cat that is big and round", "large"), ("the ears are very big and floppy", None)],
)
def test_a_size_word_said_of_the_figure_is_its_size(words: str, size: str | None, tmp_path: Path):
    """A blind tester typed "a tiny cat" and nothing was said of the size (L-general-8500)."""
    got = run(f"console.log(JSON.stringify(AvatarKit.nameMarkFromWords({json.dumps(words)})));", tmp_path)
    assert got.get("size", "") == (size or ""), got
    assert (size in got["said"]) == bool(size), got


@pytest.mark.parametrize(
    ("words", "missed"),
    [("large ears", ["large ears"]), ("a girl with a long big nose", ["big nose"]), ("medium length hair", ["medium length hair"]), ("make the ears bigger", ["bigger ears"]),
     ("a fox with a big scarf", []), ("a girl with a big smile", []), ("a tiny cat", []),
     ("her hair is long and big", ["big hair"]), ("the ears are very big and floppy", ["big ears"]), ("a cat with big and floppy ears", ["big floppy ears"])],
)
def test_a_size_asked_of_something_no_part_draws_is_said_back(words: str, missed: list, tmp_path: Path):
    """"Large ears" made the whole figure large and said "Drawn: large." (a review of L-general-8500)."""
    got = run(f"console.log(JSON.stringify(AvatarKit.nameMarkFromWords({json.dumps(words)})));", tmp_path)
    assert got.get("missed", []) == missed, got


def test_a_size_asked_of_a_part_is_said_back_and_the_part_it_has_on_is_kept(tmp_path: Path):
    """"Make the hat bigger" put a bucket hat over a knight's crown, and "a knight whose sword is huge" dropped the size unsaid."""
    got = run("""
    const say = (words, worn) => AvatarKit.nameMarkFromWords(words, worn);
    console.log(JSON.stringify([
      say("make the hat bigger", { costume: "kingarthur", hat: "crown" }), say("make the hat red", { hat: "crown" }),
      say("her glasses are too big", { eyewear: "monocle" }), say("make the hat red", {}), say("add a hat", { hat: "crown" }),
      say("a knight whose sword is huge"), say("a fox with a big scarf"),
    ]));""", tmp_path)
    assert [one["style"].get("hat") or one["style"].get("eyewear") for one in got[:5]] == ["crown", "crown", "monocle", "bucket", "bucket"], got
    assert got[1]["said"] == ["red crown"]
    assert [one.get("single") for one in got] == [["hat"], None, ["glasses"], None, None, ["sword"], ["scarf"]]
    assert not any("size" in one for one in got)


def test_a_colour_is_said_back_with_its_thing(tmp_path: Path):
    """ "a pink umbrella" drew a pink one and answered "umbrella": nothing said the colour was heard."""
    asks = ["a cat with a pink umbrella", "a blue fox", "red scarf and a green hat", "make the raincoat pink", "green eyes and red hair", "a wizard"]
    got = run(f"console.log(JSON.stringify({json.dumps(asks)}.map((one) => AvatarKit.nameMarkFromWords(one).said)));", tmp_path)
    assert got == [["cat", "pink umbrella"], ["blue fox"], ["red scarf", "green bucket hat"], ["pink raincoat"], ["green eyes", "red hair"], ["grey-bearded wizard"]], got


@pytest.mark.parametrize(
    ("words", "parts", "said"),
    [
        ("no hat", {"hat": "none"}, ["no hat"]),
        ("no red hat", {"hat": "none"}, ["no hat"]),
        ("not a wizard", {"costume": "none"}, ["not a wizard"]),
        ("not a wizard but a chef", {"costume": "chef"}, ["not a wizard", "chef"]),
        ("wizard without a hat", {"costume": "oldwizard", "hat": "none"}, ["grey-bearded wizard", "no hat"]),
        ("a fox without a hat or glasses", {"kind": "fox", "hat": "none", "eyewear": "none"}, ["fox", "no hat", "no glasses"]),
        ("no hat and a red scarf", {"hat": "none", "neck": "scarf", "extratone": "red"}, ["no hat", "red scarf"]),
        ("not a fox, a cat", {"kind": "cat"}, ["not a fox", "cat"]),
        ("not a girl", {"look": "neutral"}, ["not a girl"]),
        ("she isn't wearing a hat", {"hat": "none"}, ["no hat"]),
        ("take the glasses off", {"eyewear": "none"}, ["no glasses"]),
        ("not red hair", {"hairtone": "none"}, ["not red hair"]),
        ("green eyes, not angry", {"eyetone": "green", "mood": "none"}, ["green eyes", "not angry"]),
        ("bald and barefoot, no clothes", {"hair": "none", "shoes": "none", "outfit": "none"}, ["bald", "barefoot", "no clothes"]),
        ("not just a wizard", {"costume": "oldwizard"}, ["grey-bearded wizard"]),
        ("ditch the hat", {"hat": "none"}, ["no hat"]),
        ("get rid of the shades", {"eyewear": "none"}, ["no shades"]),
        ("wings off, scarf on", {"back": "none", "neck": "scarf"}, ["no wings", "scarf"]),
        ("no idea", {}, []),
    ],
)
def test_no_without_and_not_take_a_part_off(words: str, parts: dict, said: list, tmp_path: Path):
    """"no hat" drew a bucket hat, and "not a wizard" a wizard."""
    got = run(f"console.log(JSON.stringify(AvatarKit.nameMarkFromWords({json.dumps(words)})));", tmp_path)
    assert got == {"style": parts, "said": said}


def test_a_part_taken_off_is_gone_from_the_drawing(tmp_path: Path):
    """A dragon kept its own wings, and the cool mood its shades, under "None"."""
    got = run(DRAW + """
    const has = (style, mark) => draw(style).includes(mark);
    console.log(JSON.stringify([has({ kind: "dragon" }, "nm-wing"), has({ kind: "dragon", back: "none" }, "nm-wing"),
      has({ mood: "cool" }, "nm-eyewear"), has({ mood: "cool", eyewear: "none" }, "nm-eyewear"), draw({ kind: "fox" }) !== draw({ kind: "fox", coat: "blue" })]));
    """, tmp_path)
    assert got == [True, False, True, False, True]


def test_a_colour_alone_is_for_the_whole_of_it(tmp_path: Path):
    assert run('console.log(JSON.stringify(AvatarKit.nameMarkFromWords("can you make him blue instead").whole));', tmp_path) == "blue"


def test_words_change_only_the_parts_they_name(tmp_path: Path):
    """Draw replaced the whole saved style: a dozen picked parts went for "blue eyes"."""
    picked = {
        "kind": "person", "look": "feminine", "skin": "tan", "hair": "bob", "hairtone": "auburn", "eyes": "round", "marks": "freckles", "outfit": "hoodie",
        "outfittone": "teal", "hat": "beret", "eyewear": "glasses", "neck": "scarf", "hand": "mug", "set": "fresh", "variant": 7,
    }
    script = f"""
    const picked = {json.dumps(picked)};
    const put = (text, style = picked) => AvatarKit.nameMarkPutOn(style, AvatarKit.nameMarkFromWords(text).style);
    console.log(JSON.stringify({{ eyes: put("blue eyes"), hat: put("no hat"), chef: put("a chef"), not: put("not a chef", put("a chef")), tone: put("not red hair") }}));
    """
    got = run(script, tmp_path)
    assert got["eyes"] == {**picked, "eyetone": "blue"}
    assert got["hat"] == {**picked, "hat": "none"}
    #: A costume is its own clothes: it takes the place of the parts it brings, and the rest stays.
    brings = {"outfit", "outfittone", "hat", "hand"}
    assert got["chef"] == {**{k: v for k, v in picked.items() if k not in brings}, "costume": "chef"}
    assert "costume" not in got["not"]
    assert got["tone"] == {k: v for k, v in picked.items() if k != "hairtone"}


def test_a_figure_said_whole_starts_afresh(tmp_path: Path):
    """A blind tester's cat kept the wizard hat, beard and cloak of the dragon before it."""
    said = {
        "a cosy cat with round glasses and a scarf, small": True, "red panda with an umbrella": True,
        "make it a dragon": False, "turn her into a fox": False, "a cat instead": False, "blue eyes": False, "a wizard hat": False,
        "the cat should be bigger": False, "my cat is too small": False, "the fox needs a hat": False, "my old cat": True,
    }
    script = f"""const all = {json.dumps(list(said))};
    console.log(JSON.stringify(all.map((text) => AvatarKit.nameMarkIsNew(text, AvatarKit.nameMarkFromWords(text).style))));"""
    assert run(script, tmp_path) == list(said.values())
    studio = (ROOT / "frontend" / "js" / "companion-studio.js").read_text(encoding="utf-8")
    assert "const under = fresh ? {} : read();" in studio and "nameMarkPutOn(under, style)" in studio
    assert 'stands && !size ? " Your own figure has one size."' in studio


def test_something_of_a_colour_is_held(tmp_path: Path):
    """"Holding something pink" gave nothing pink, and turned a cat pink."""
    got = run("""const put = (text) => AvatarKit.nameMarkPutOn({}, AvatarKit.nameMarkFromWords(text).style);
    console.log(JSON.stringify([put("a dragon wizard in a purple robe holding something pink"), put("a cat with something red")]));""", tmp_path)
    assert got[0]["handtone"] == "pink" and got[0]["outfittone"] == "purple" and "hand" not in got[0]
    assert got[1] == {"kind": "cat", "handtone": "red", "hand": "balloon"}


def test_every_saying_names_a_part_there_is(tmp_path: Path):
    """A saying that points at a part that was renamed would do nothing when typed."""
    got = run("""
    const options = Object.fromEntries(PROFILE_LOOK_PARTS.map(([key, , list]) => [key, list()]));
    const bad = [];
    for (const [saying, rows] of AvatarKit.nameMarkSayings()) for (const [part, value] of rows) if (part === "colour" ? !options[value] : !options[part]?.includes(value)) bad.push(`${saying}: ${part} ${value}`);
    console.log(JSON.stringify(bad));
    """, tmp_path)
    assert got == []


def test_the_crown_of_the_hair_overlaps_the_rest(tmp_path: Path):
    """Edge to edge, the two pieces left a pale line across the hair at every size over 100 px."""
    svg = run(DRAW + 'console.log(JSON.stringify(draw({ hair: "crop" }, "Marisol", "figure", 180)));', tmp_path)
    crown = svg.split('-hc"', 1)[1][:200]
    assert "translate(0 0.5)" in crown, crown


def test_a_raised_arm_turns_at_its_shoulder_in_a_plain_drawing():
    css = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    arms = (ROOT / "frontend" / "js" / "avatars-wear.js").read_text(encoding="utf-8")
    assert '"50.5 56"' in arms
    assert "svg.nm-figure .nmb-arm-r { transform-box: view-box; transform-origin: 50.5px 56px; }" in css


def test_a_tooltip_says_what_it_wears(tmp_path: Path):
    got = run(DRAW + """
    const title = (style) => K.nameMarkTryOn(style, () => nameMarkTitle(nameMood("Marisol")));
    const all = [];
    for (const [key, , options] of PROFILE_LOOK_PARTS) for (const value of options()) all.push(title({ mood: "none", [key]: value }));
    console.log(JSON.stringify({ bad: all.filter((one) => /undefined|null|\\ba [aeiou]/.test(one)), thor: title({ costume: "thor", mood: "none", hand: "umbrella" }) }));
    """, tmp_path)
    assert got["bad"] == []
    assert "dressed as Thor" in got["thor"] and "with an umbrella" in got["thor"]


def test_the_pickers_leave_out_what_the_figure_cannot_wear(tmp_path: Path):
    """L-general-8500: skin and hair were offered on a fox, whose drawing has neither. Every part left out changes nothing on that figure, and
    skin, hair and a creature's colour are left in wherever they do."""
    studio = (ROOT / "frontend" / "js" / "companion-studio.js").read_text(encoding="utf-8")
    got = run(studio + DRAW + """
    const wrong = [];
    const options = Object.fromEntries(PROFILE_LOOK_PARTS.map(([key, , list]) => [key, list()]));
    for (const kind of [...options.kind, ""]) {
      const base = kind ? { kind } : {};
      const idle = K.nameMarkIdleParts("Marisol", base);
      for (const key of ["skin", "hair", "hairtone", "ears", "coat"]) {
        const changes = new Set(options[key].filter((value) => value !== "none").map((value) => draw({ ...base, [key]: value }))).size > 1;
        if (changes === idle.includes(key)) wrong.push(`${kind || "from the name"} ${key} ${changes}`);
      }
    }
    console.log(JSON.stringify(wrong));
    """, tmp_path)
    assert got == []


def test_a_coat_kept_from_a_creature_leaves_a_person_alone(tmp_path: Path):
    """A black coat picked for a cat and kept turned a person's mouth and lashes white."""
    got = run(DRAW + """
    console.log(JSON.stringify(["person", "elf"].map((kind) => draw({ kind, coat: "black" }) === draw({ kind }))));
    """, tmp_path)
    assert got == [True, True]


def test_a_hat_and_a_held_thing_count_where_it_stands():
    """L-general-8500: only the 64 by 92 box counted, so a hat stood over words and an umbrella went past a phone's edge."""
    shape = (ROOT / "frontend/js/avatars-shape.js").read_text(encoding="utf-8")
    start = shape.index("  nmb.wide = {")
    wide = shape[start : shape.index("\n  };\n", start) + 6]
    script = f"""
const NMB_W = 64, NMB_DROP = 0, innerWidth = 390;
const nmb = {{ scale: 1 }};
{wide}
nmb.wide.read = function () {{ return Object.assign(this, this.now); }};
const at = (now, x) => {{ nmb.wide.now = now; return [nmb.wide.within(x), nmb.wide.boxes(100, 100, "stand", "").length]; }};
const plain = {{ left: 0, top: 9, right: 9 }}, umbrella = {{ left: 1, top: 9, right: 24 }}, hat = {{ left: 1, top: 22, right: 9 }};
console.log(JSON.stringify([at(plain, 100), at(umbrella, 390), at(hat, -5), nmb.wide.boxes(100, 100, "sit", "peek").length, nmb.wide.boxes(100, 100, "stand", "")[0].top]));
"""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [[100, 0], [390 - 64 - 24, 1], [1, 1], 0, 82]
    assert "nmb.wide?.boxes(x, y, pose, legs)" in shape, "the placement asks for it"
    assert "nmb.wide.within(spot.x)" in (ROOT / "frontend/js/avatars-travel.js").read_text(encoding="utf-8"), "a move stays in the window"


def test_a_frog_wears_its_glasses_on_its_eyes(tmp_path: Path):
    """A frog's eyes are up on its head: the wizard's half-moons hung under its mouth."""
    got = run("""const K = AvatarKit; const at = (kind) => {
      const html = K.nameMarkTryOn({ kind, costume: "oldwizard" }, () => K.drawCharacter("Marisol", 64, "figure").html());
      return html.slice(html.indexOf("nm-eyewear")).match(/cy="(-?[\\d.]+)"|d="M[\\d.]+ (-?[\\d.]+)/).slice(1).find(Boolean); };
    console.log(JSON.stringify([+at("frog"), +at("cat")]));""", tmp_path)
    assert got[0] < 10 < got[1]


def test_the_menu_edits_your_own_character():
    menu = (ROOT / "frontend/js/companion-menu.js").read_text(encoding="utf-8")
    row = menu[menu.index("function nameMarkBuddyMakerRow(") :]
    assert 'if (who !== "custom" && who !== "me") return null;' in row
    assert "`ph:pencil-simple ${label}`, run: () => nameMarkBuddyMakeIt(who)" in row
    assert "nameMarkBuddyMakerRow(who)];" in menu


def test_a_search_lands_on_a_row_with_no_box_of_its_own():
    """A label drawn as `display: contents` has no place to scroll to: the row is landed on."""
    find = (ROOT / "frontend/js/settings-find.js").read_text(encoding="utf-8")
    assert 'el.getClientRects().length ? el : el.closest(".setting-row")' in find
    assert "settingRowPeek" in (ROOT / "frontend/js/settings-pane-tools.js").read_text(encoding="utf-8")
