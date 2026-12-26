"""L-general-8500 (the owner, 2026-12-26): "implement a random name generator in the profile name settings and for custom
companions etc". `name-maker.js` makes the name; a button beside each name field asks for one."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import FRONTEND_DIR

JS = FRONTEND_DIR / "js"
MAKER = (JS / "name-maker.js").read_text(encoding="utf-8")
SETTINGS = (FRONTEND_DIR / "surfaces" / "settings.html").read_text(encoding="utf-8")
BUTTONS = {
    "pref-display-name": ("person", "pref-display-name-random"),
    "avatar-buddy-name": ("companion", "avatar-buddy-name-random"),
    "avatar-buddy-preset-name": ("companion", "avatar-buddy-preset-random"),
    "persona-name": ("persona", "persona-name-random"),
}


def _run(body):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    head = """
const said = [], toasts = [], events = [];
class Event { constructor(type) { this.type = type; } }
const field = { id: "f", value: "", maxLength: 30, dispatchEvent: (e) => events.push([e.type, field.value]) };
const document = { getElementById: () => field };
const announce = (t) => said.push(t);
const toast = (t, bad, more) => toasts.push([t, more]);
const SURFACES = {};
let seed = 7;
const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
"""
    script = head + MAKER + "\nconst out = (v) => process.stdout.write(JSON.stringify(v));\n" + body
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)


@pytest.mark.parametrize("kind", ["person", "companion", "persona"])
def test_names_are_many_and_plain_and_never_repeat_at_once(kind):
    names = _run(f'out(Array.from({{ length: 400 }}, () => SURFACES.nameMaker.make("{kind}", {{ max: 30, random }})));')
    assert len(set(names)) > 60
    for at, name in enumerate(names):
        assert re.fullmatch(r"[A-Z][a-z]+( (the )?[A-Z][a-z]+)?", name), name
        assert len(name) <= 30
        assert name not in names[max(0, at - 16) : at], name


def test_a_companions_name_suits_its_kind():
    names = _run('out(Array.from({ length: 200 }, () => SURFACES.nameMaker.make("companion", { about: "octopus", random })));')
    sea = [n for n in names if re.match(r"(Coral|Ripple|Puddle|Bubbles|Marina|Splash|Kelp|Tidepool|Barnacle|Lagoon|Driftwood|Captain Brine)", n)]
    assert 60 < len(sea) < 160


def test_every_kind_a_theme_names_is_a_kind_the_app_draws():
    drawn = "".join((JS / name).read_text(encoding="utf-8") for name in ("avatars.js", "avatars-parts.js"))
    for kinds in re.findall(r'^    \["([a-z ]+)", "', MAKER, re.M):
        for kind in kinds.split():
            assert re.search(rf"(?m)[{{ ,]{kind}: \{{", drawn), kind


def test_a_taken_name_is_not_given():
    names = _run("""
const pets = new Set(Array.from({ length: 300 }, () => SURFACES.nameMaker.make("companion", { random })));
const taken = [...pets].slice(0, 40);
out([taken, Array.from({ length: 200 }, () => SURFACES.nameMaker.make("companion", { avoid: taken, random }))]);""")
    assert not set(names[0]) & set(names[1])


def test_a_press_types_the_name_and_a_typed_one_can_be_had_back():
    first, second, back = _run("""
const button = { dataset: { nameFor: "f", nameKind: "person" } };
field.value = "Sam Sample";
SURFACES.nameMaker.fill(button);
const first = { value: field.value, events: [...events], said: [...said], toasts: toasts.length };
SURFACES.nameMaker.fill(button);
const second = { value: field.value, toasts: toasts.length };
toasts[0][1].action[1]();
out([first, second, field.value]);""")
    assert first["value"] != "Sam Sample"
    assert first["events"] == [["input", first["value"]], ["change", first["value"]]], "the field saves and redraws as typed"
    assert first["said"] == [first["value"]]
    assert first["toasts"] == 1
    assert second["value"] != first["value"]
    assert second["toasts"] == 1, "one of our own names is not worth a notice"
    assert back == "Sam Sample"


def test_a_field_whose_save_offers_undo_gets_no_second_notice():
    """The profile name's autosave says "Name: Sam to Kei" with its own Undo; two notices for one press showed (measured)."""
    toasts = _run("""
field.value = "Sam Sample";
SURFACES.nameMaker.fill({ dataset: { nameFor: "f", nameKind: "person" } }, { saves: true });
out(toasts);""")
    assert toasts == []


def test_each_name_field_has_its_button_and_the_button_its_press():
    wiring = (JS / "settings-controls-appearance.js").read_text(encoding="utf-8")
    for field, (kind, button) in BUTTONS.items():
        tag = re.search(rf'<button type="button" id="{button}"[^>]*>', SETTINGS)
        assert tag, field
        assert f'data-name-for="{field}"' in tag[0]
        assert f'data-name-kind="{kind}"' in tag[0]
        assert 'aria-label="Random name' in tag[0]
        assert f'"{button}"' in wiring
    welcome = (JS / "onboarding.js").read_text(encoding="utf-8")
    assert 'ensureModule("nameMaker")' in welcome


def test_a_settings_pane_shown_again_is_filled_again():
    """Undo of a profile name put the saved name back and left the other in the field: `arrival?.ready(fill())` never
    called `fill` when the pane was already the one in front, since it has no arrival."""
    show = (JS / "settings.js").read_text(encoding="utf-8")
    body = show[show.index("function showSettingsSection(name") :]
    assert "if (!arrival) fillSettingsSection(name);" in body[: body.index("\n}\n")]
