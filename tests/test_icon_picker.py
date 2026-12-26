"""The one icon and emoji picker (MINDMAP_PLAN.md decisions 43 to 46; INBOX 642).

The owner: "an emoji and icon widget library which can be dragged and placed in
the whiteboard and mindmap and which are also available in text editors and
formatting toolbars". One lazy module, `icon-picker.js`, opened by every surface
that offers an icon or an emoji. What this holds:

- it is fetched with its own stylesheet on first use (`pickIconOrEmoji`), so
  the boot budget does not pay for it;
- every emoji it offers is one a map topic's icon slot accepts (the server's
  `_is_one_emoji`), so no pick is refused on save;
- it is the only new emoji table (the document editor's `:shortcode:` table
  predates it), and the surfaces that offer a glyph open it;
- the recipe index names it.
"""

from __future__ import annotations

from tests._app_js import frontend_text, with_pieces
import json
import re
from pathlib import Path

from tessellate.api.routes_whiteboard import _is_one_emoji
from tests import _js_scope
from tests._design import design_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
PICKER = _js_scope.unwrapped((JS / "icon-picker.js").read_text(encoding="utf-8"))
APP = (JS / "app.js").read_text(encoding="utf-8")


#: The emoji are a vendored table now (L-ui-modernisation-1375), fetched by the picker on first use.
EMOJI = json.loads((ROOT / "frontend" / "vendor" / "emoji" / "emoji.json").read_text(encoding="utf-8"))

#: The document editor's 248 `:shortcode:` names before the full table came in: every one
#: still completes (frozen here, since the table that held them is gone).
OLD_SHORTCODES = (
    "+1 -1 100 airplane alarm_clock alien angry apple arrow_down arrow_left arrow_right arrow_up art "
    "astonished avocado balloon ballot_box_with_check banana bangbang bar_chart basketball bear bee beer "
    "bell bike birthday black_circle black_heart blue_circle blue_heart blush book books boom brain "
    "broken_heart bug bulb butterfly cake calendar camera car cat chart_with_downwards_trend "
    "chart_with_upwards_trend checkered_flag cherry_blossom clap clipboard cloud clown_face coffee "
    "cold_face cold_sweat computer confetti_ball confounded confused cowboy_hat_face credit_card "
    "crossed_fingers cry dart deciduous_tree dizzy dog dollar droplet earth_africa email envelope "
    "evergreen_tree exclamation exploding_head expressionless eyes face_with_monocle file_folder fire "
    "fist flashlight flushed four_leaf_clover fox_face gear ghost gift globe_with_meridians green_circle "
    "green_heart grimacing grin hamburger hammer handshake headphones hear_no_evil heart heart_eyes "
    "heavy_check_mark heavy_minus_sign heavy_plus_sign hospital hot_face hourglass house hugs inbox_tray "
    "innocent iphone joy key keyboard kissing_heart laughing link lock mag mask medal_sports mega memo "
    "money_mouth_face money_with_wings moneybag movie_camera muscle musical_note nerd_face neutral_face "
    "no_entry no_mouth notebook ocean octopus office ok_hand open_hands open_mouth orange_heart "
    "outbox_tray owl package panda_face paperclip partying_face pen pencil2 penguin pensive phone pizza "
    "pleading_face point_down point_left point_right point_up poop pray purple_heart pushpin question "
    "rage rainbow raised_eyebrow raised_hand raised_hands recycle red_circle relieved robot rocket rofl "
    "roll_eyes rose round_pushpin school scissors scream see_no_evil seedling shushing_face skull "
    "sleeping sleepy slightly_frowning_face slightly_smiling_face smile smiley smirk snake snowflake sob "
    "soccer sparkles sparkling_heart speak_no_evil star star2 star_struck stuck_out_tongue sunflower "
    "sunglasses sunny sweat_smile taco tada tea thinking thumbsdown thumbsup tired_face train "
    "triangular_flag_on_post triumph trophy turtle tv umbrella unamused unicorn unlock upside_down_face v "
    "video_game warning watch wave whale white_check_mark white_circle wine_glass wink woozy_face "
    "world_map worried wrench writing_hand x yawning_face yellow_circle yellow_heart yum zany_face zap "
    "zipper_mouth_face "
).split()


def test_the_picker_is_fetched_on_first_use_with_its_own_styles():
    """Not at boot: `LAZY_MODULES.iconPicker` names the stylesheet and the
    script, `LAZY_ENTRY_POINTS` stands in for `openIconPicker`, and every
    caller goes through the one door in editor.js (a boot script every
    caller reaches) rather than calling `openIconPicker` itself."""
    app = (JS / "app.js").read_text(encoding="utf-8")
    assert 'iconPicker: ["/css/icon-picker.css", "/js/icon-picker.js", "/js/icon-picker-icons.js"]' in (JS / "lazy-entries.js").read_text(encoding="utf-8")
    editor = frontend_text("editor.js")
    loader = editor[editor.index("function pickIconOrEmoji(") :][:400]
    assert 'iconPicker: ["openIconPicker"]' in app and "openIconPicker(options)" in loader
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert "/js/icon-picker.js" not in index and "/css/icon-picker.css" not in index, "the picker must not load at boot"
    for path in JS.glob("*.js"):
        if path.name in ("icon-picker.js", "editor.js", "editor-boot.js"):
            continue
        assert "openIconPicker(" not in path.read_text(encoding="utf-8"), f"{path.name} calls openIconPicker; use pickIconOrEmoji"


def test_every_emoji_offered_is_one_a_topic_icon_accepts():
    """All of Unicode's emoji to 15.0, in nine groups, each one glyph a map topic's icon slot takes."""
    groups = EMOJI["groups"]
    assert [g["key"] for g in groups] == ["smileys", "people", "nature", "food", "travel", "activities", "objects", "symbols", "flags"]
    count = 0
    for group in groups:
        for row in group["items"]:
            glyph, name = row[0], row[1]
            assert name and name == name.strip(), (group["key"], glyph)
            assert _is_one_emoji(glyph), (group["key"], name, [hex(ord(c)) for c in glyph])
            count += 1
    assert count >= 1800, count


def test_the_surfaces_that_offer_a_glyph_open_the_one_picker():
    map_js = frontend_text("whiteboard-map.js")
    assert "pickIconOrEmoji(" in map_js[map_js.index("function wbMapOpenIconPicker") :][:800]


def test_no_third_emoji_table():
    """The vendored table and nothing else (the document editor's shortcodes come
    from it, and the picker's own escaped list is gone): a script with dozens of
    escaped pictographs is an emoji table."""
    tables = sorted(
        path.name
        for path in JS.glob("*.js")
        if len(re.findall(r"\\u\{1F[0-9A-Fa-f]{3}\}", path.read_text(encoding="utf-8"))) > 40
    )
    #: avatars-mood.js holds emoji the companion recognises in what a person typed
    #: (matchers, not a table to pick from: test_no_ui_emoji.py says so).
    assert tables == ["avatars-mood.js"], tables
    assert "/vendor/emoji/emoji.json" in PICKER


def test_the_recipe_index_names_it():
    design = design_text()
    assert "`openIconPicker(" in design


def test_every_shortcode_aliases_a_picker_emoji_and_the_old_248_survive():
    """The document editor's `:shortcode:` names are GitHub's, the table's fourth
    column: each names a picker emoji by construction, and the 248 names the
    editor had before the full table all still resolve."""
    codes = {}
    for group in EMOJI["groups"]:
        for row in group["items"]:
            for code in (row[3] if len(row) > 3 else "").split():
                assert re.fullmatch(r"[a-z0-9_+\-]+", code), code
                codes.setdefault(code, row[0])
    assert len(OLD_SHORTCODES) == 248
    assert [code for code in OLD_SHORTCODES if code not in codes] == []
    assert {"heart", "+1", "-1", "fire", "umbrella", "bug", "confounded"} <= set(codes)
    assert len(codes) >= 1500, len(codes)
    # The completion asks the picker lazily, at call time, and says so to the loader.
    prose = with_pieces("documents-prose.js")
    assert "window.iconShortcodes?.()" in prose and 'ensureModule("iconPicker")' in prose
    assert "DOC_EMOJI_SOURCE" not in prose
