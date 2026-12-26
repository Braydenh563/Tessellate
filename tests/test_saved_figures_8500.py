"""Source text: none; a drawing is markup, so the check runs the files under node and holds what they draw.
Every figure already saved draws as it did (L-general-8500, the owner's rule for the wider builder): a name with nothing picked, and a
style saved with the parts the builder had on 2026-12-26, draw the same markup they drew that day, at the face, the small mark and the figure.
`tests/fixtures/saved_figures.json` holds the hashes, taken from the drawing code before the new parts came in.
The creatures' were taken again when their weak bodies were redrawn in place (every pick kept); no person's was: a name that draws a person
has the hash of that first day, but for "Robot chef", which is a robot in a chef's hat now."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "tests" / "fixtures" / "saved_figures.json"
MODES = ("figure", "mark", "mini")
NAMES = [
    "Rosalind", "Teo", "Marisol", "Ifeoma", "Anders", "Priya", "Kwame", "Yuki", "Bram", "Noor", "Celeste", "Dov", "Buddy", "xqzptv", "asdfgh",
    "Wizard Ada", "Pirate Finn", "Sleepy panda", "Robot chef", "Dragon knight", "Fox reader", "Angry gnome", "Happy otter", "Pumpkin",
    "Zeus", "Thor", "Pokemon trainer", "Harry Potter", "Kitsune", "Space hero", "Cactus", "Snowman", "Guitar friend", "Straw hat",
]
CREATURES = (
    "panda bear koala mouse monkey cat fox wolf tiger lion bunny dog frog pig owl chick duck bird hamster sheep cow deer unicorn dragon dino shark snake "
    "axolotl crab raccoon hedgehog sloth capybara bee mermaid elf goblin troll gnome genie mummy zombie minotaur medusa cyclops phoenix yeti penguin "
    "ghost alien octopus bat"
).split()
PARTS = {
    "look": "masculine feminine neutral",
    "mood": "happy excited calm cool cute sly evil sleepy dramatic love laughing unimpressed surprised serious nervous confused hungry greedy sad angry "
    "starstruck uwu dizzy sick dead drunk none",
    "hair": "crop sweep quiff curtains messy curls wavy long waves bob bun ponytail locs undercut spiky mohawk fringe slick longcurls buzzline none short pigtails",
    "hairtone": "black espresso brown chestnut auburn copper honey blond platinum",
    "skin": "porcelain fair peach tan olive brown deep",
    "outfit": "tee hoodie scoop collar sweater blazer suit dress none",
    "hat": "hat chefhat cowboy partyhat crown tiara tricorn cap beanie flowercrown bandana headband none",
    "eyewear": "glasses squareglasses monocle goggles threed starglasses heartglasses visor shades none",
    "hand": "thumbsup peace wave beer wine mug sword magnifier mic book phone flower pizza donut sushi balloon tableflip controller pickaxe axe hammer "
    "blaster bow wand fishingrod paintbrush spear trident none",
}


def jobs() -> list[dict]:
    figures = [{"key": name, "seed": name} for name in NAMES + [f"{c} pal" for c in CREATURES]]
    figures += [{"key": f"{name} {look}", "seed": name, "prefs": {"face-look": look}} for name in NAMES[:12] for look in ("masculine", "feminine")]
    figures += [{"key": f"{k}={v}", "seed": "Marisol", "style": {k: v}} for k, values in PARTS.items() for v in values.split()]
    figures += [{"key": f"take {n}", "seed": "Marisol", "style": {"variant": n}} for n in range(1, 40)]
    lists = {k: v.split() for k, v in PARTS.items()}
    for n in range(80):  # Whole saved styles: every part picked, each list walked at its own step.
        figures.append({"key": f"whole {n}", "seed": NAMES[n % 20], "style": {k: v[(n * (i + 3) + i) % len(v)] for i, (k, v) in enumerate(lists.items())}})
    return [{**f, "key": f"{f['key']} / {mode}", "mode": mode} for f in figures for mode in MODES]


def draw(work: list[dict], tmp_path: Path, front: Path = ROOT / "frontend") -> dict[str, str]:
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    listed = tmp_path / "jobs.json"
    listed.write_text(json.dumps(work), encoding="utf-8")
    run = subprocess.run([node, str(ROOT / "tests" / "_figure_harness.js"), str(front), str(listed)], capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


def test_every_saved_figure_draws_as_it_did(tmp_path: Path) -> None:
    saved = json.loads(SAVED.read_text(encoding="utf-8"))
    now = draw(jobs(), tmp_path)
    assert len(saved) == len(now) > 800
    changed = [key for key in saved if now.get(key) != saved[key]]
    assert not changed, f"{len(changed)} saved figures draw differently: {changed[:8]}"
