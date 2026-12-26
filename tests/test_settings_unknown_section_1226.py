"""Source text: the opener needs the whole page to run. Settings asked for a pane it does not have opens General,
not an empty window (L-general-6364)."""

from pathlib import Path


def test_a_pane_that_is_not_there_is_general():
    js = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")
    opener = js.split("async function openSettingsModal", 1)[1].split("showSettingsSection(section)", 1)[0]
    landed, _, rest = opener.partition("scrollToId = settingsLanding(section, scrollToId);")
    #: After the group ids ("learned") have been read as their pane, or they would fall to General too.
    assert rest.index('section = holder.id.slice("settings-".length);') < rest.index('if (!SETTINGS_SECTIONS.includes(section)) section = "general";')
