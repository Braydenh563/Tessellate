"""Source text: this is browser behaviour, measured in the running app by a Playwright run (numbers in the commit); the test keeps the line that makes it so. L-documents-279: the palette offers Run only for runnable types."""

from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "documents-commands.js").read_text(encoding="utf-8")


def test_run_commands_are_gated_on_the_runnable_test():
    for cid in ("run", "run-tests", "run-selection", "run-cell"):
        row = SRC.split(f'{{ id: "{cid}",', 1)[1].split("run: () =>", 1)[0]
        assert "runs: true" in row, cid
    assert "command.runs" in SRC and "window.docRunnable?.(type)" in SRC  # the gate takes the type the list was built for
