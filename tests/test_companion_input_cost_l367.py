"""Source text: a press costs the same with the companion on as off (L-ui-modernisation-367).

Two costs landed inside the frame that shows a press's own work. The Library's cross-fade was page-wide, so it
restyled the companion's figure with everything else: a filter chip with Atlas was a 2,535-element, 223 ms recalc at
4x (942 elements, 86 ms off; scratch chip trace); on `#tab-library` alone it is about 200 elements either way. And
an input woke the resting figure in the next task, about a hundred loops played and the morph started before that
frame was drawn; it now waits for the first idle moment. pytest runs no browser, so the source text is the check.
"""

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
RENDER = (JS / "library-render.js").read_text(encoding="utf-8")
LIFE = (JS / "atlas-life.js").read_text(encoding="utf-8")


def test_the_librarys_cross_fade_is_on_its_tab_with_the_page_as_a_fallback():
    assert (
        'const fade = $("tab-library")?.startViewTransition ? $("tab-library") : document;'
        in RENDER
    )
    assert "fade.startViewTransition(() => updateDOM())" in RENDER
    assert "document.startViewTransition(" not in RENDER


def test_an_inputs_wake_waits_for_an_idle_moment_and_the_rest_stays_quiet_until_then():
    idle = LIFE[LIFE.index("atlasTailCalm.rest.idle = () => {") :]
    idle = idle[: idle.index("\n  };") + 5]
    assert "requestIdleCallback(go, { timeout: r.wakeMs })" in idle
    assert "if (r.idleAsk) return;" in idle, "one wake asked for at a time"
    assert re.search(r"rest\.quiet = \(\) => \{[^}]*!!r\.idleAsk", LIFE), (
        "no frame wakes it while the ask waits"
    )
    assert "!rest.idleAsk &&" in LIFE, "the figure is not shed while its wake waits"
    # Defined before the listener, so the rest harnesses (test_atlas_flat_251, test_companion_rest_w14) include it.
    assert LIFE.index("atlasTailCalm.rest.idle = () => {") < LIFE.index(
        "for (const type of typeof document.addEventListener"
    )


def test_the_hover_reaction_waits_for_the_frame_that_shows_the_hover():
    # In the pointer event, its expression and look were written into the frame that drew the face's :hover.
    build = (JS / "avatars-build.js").read_text(encoding="utf-8")
    assert 'nmb.afterClean(() => { if (face.matches(":hover")) nameMarkBuddyHover(0); });' in build


def test_a_pointer_passing_over_it_does_not_brighten_it():
    # The brighten swaps the mood on every layer (a whole-figure restyle, and the swap back 1.8s later); a sweep
    # across the companion paid both (companionlag pass at 4x CPU: +88ms over off). It waits for a resting pointer.
    build = (JS / "avatars-build.js").read_text(encoding="utf-8")
    go = (JS / "avatars-go.js").read_text(encoding="utf-8")
    assert re.search(r"const NMB_NOTICE_MS = (\d+);", go) and 250 <= int(re.search(r"const NMB_NOTICE_MS = (\d+);", go)[1]) <= 600
    enter = build[build.index('face.addEventListener("pointerenter"') :]
    enter = enter[: enter.index("});\n    face.addEventListener")]
    assert "notice = setTimeout(brighten, NMB_NOTICE_MS);" in enter
    unpet = build[build.index("const unpet = () =>") :]
    unpet = unpet[: unpet.index("\n")]
    assert "[pet, notice].forEach(clearTimeout)" in unpet, "leaving the face before the wait is up cancels it"
    assert 'face.addEventListener("pointerleave", unpet);' in build
