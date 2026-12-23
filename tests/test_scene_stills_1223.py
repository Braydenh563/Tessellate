"""Source text: what blocks a page is the graphics driver's own work, which no test here has; the shape that waits is held.

The owner's log, 2026-12-23: opening Settings, Appearance stood still for 0.5 to 2.3 s a scene while the small pictures of the
scenes were drawn. Each program was asked whether it had linked straight after linking, each picture was painted in one task,
and the finished frame was read back before the graphics card had drawn it. Measured with `screensaverScene.picture` in the
sandbox, the longest task: Lake 1,242 ms to 96, Paper, Deep and Wash 294 to 426 ms to none over 50.
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR


def _read(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _body(source: str, head: str) -> str:
    at = source.index(head)
    return source[at : source.index("\n    }\n", at)]


def test_a_program_is_not_waited_on():
    stage = _read("screensaver-stage.js")
    assert "KHR_parallel_shader_compile" in stage
    assert "LINK_STATUS" not in _body(stage, "    program(name, vs, fs) {")
    made = _body(stage, "    made(name, one) {")
    assert made.index("COMPLETION_STATUS_KHR") < made.index("LINK_STATUS")
    #: What draws with a program that is still being made draws nothing.
    for head in ("    use(made, values) {", "    fill(made, box"):
        assert "if (!made) return;" in _body(stage, head)


def test_a_scene_is_ready_when_the_card_has_drawn_it():
    stage, scene = _read("screensaver-stage.js"), _read("screensaver.js")
    caught = _body(stage, "    async caughtUp(again) {")
    assert "fenceSync" in caught and "clientWaitSync(mark, 0, 0)" in caught
    begin = scene[scene.index("  async function begin(kit) {") :]
    assert begin.index("caughtUp") < begin.index("dataset.ready")


def test_a_small_picture_gives_the_page_its_turn_between_two_paintings():
    painted = _read("screensaver.js").split("async function painted(kit) {")[1].split("\n  }\n")[0]
    assert re.search(r"await new Promise\(\(go\) => \(run\.small \? setTimeout\(go\)", painted)
