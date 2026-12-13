"""L-world-class-927: the companionreact private-note step stages the figure on a perch, never on the air.

The hide act was gone (act empty) in 6 of 22 runs at 4x to 6x CPU. Traced at 6x with a setter on `nmb.act`: the sweep
staged the figure as `{ kind: 'air' }`, the look read that as "its perch went" (INBOX 582), `nameMarkBuddyPerchGone`
moved it and `nameMarkBuddyGo` ended the act, all inside the sweep's 250 ms read once the look ran late. 9 of 12 private
notes lost the act staged on the air, 0 of 12 staged by `nameMarkBuddyDrop`, and 0 of 9 left on its own perch: the
app was right to take a figure off the air, so the staging is what changed.
"""

from pathlib import Path

SWEEP = (Path(__file__).resolve().parent.parent / "scratchpad" / "ui-sweeps" / "companionreact.js").read_text()


def test_the_hide_step_does_not_stage_the_figure_on_the_air():
    step = SWEEP[SWEEP.index("A private note: covers its eyes") : SWEEP.index("A toast: a look")]
    assert "kind: 'air'" not in step
    assert "nameMarkBuddyDrop(" in step
