"""Source text: this is browser behaviour, measured in the running app by a Playwright run (numbers in the commit); the test keeps the line that makes it so. L-documents-272: a successful save clears the failure sentence."""

from pathlib import Path

SAVE = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "documents-save.js").read_text(encoding="utf-8")


def test_a_successful_save_clears_the_error_status():
    tail = SAVE.split("docSaveFailedSaid = false;", 1)[1].split('$("doc-saved").textContent = "Saved"', 1)[0]
    assert 'classList.remove("error")' in tail
    assert '$("doc-status").textContent = ""' in tail
