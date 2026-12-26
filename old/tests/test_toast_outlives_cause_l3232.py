"""L-general-3232: a notice that something failed goes when it has worked.

A document's save failed once, its retry went through, the status bar said
"Saved", and the toast "Couldn't save the document" stayed up for the rest of
its nine seconds. A toast can now say what it is `about`; `toast.over(about)`
takes it down. The same for the notices with no end of their own (`sticky`):
reading corrections saved when the server came back, a device answered in
Settings, other devices turned back on.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

STATUS = frontend_text("status.js")


def _node(script: str) -> object:
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _between(source: str, start: str, end: str) -> str:
    at = source.index(start)
    return source[at : source.index(end, at)]


def test_over_takes_down_every_notice_about_that_and_no_other():
    over = _between(STATUS, "toast.over = ", "\n};\n") + "\n};\n"
    got = _node(
        """
const toast = {}; const left = [];
const notes = [{ about: "doc-save", n: 1 }, { n: 2 }, { about: "lan-off", n: 3 }, { about: "doc-save", n: 4 }];
const document = { querySelectorAll: () => notes };
function dismissToast(note) { left.push(note.n); }
"""
        + over
        + 'toast.over("doc-save"); toast.over("nothing"); console.log(JSON.stringify(left));'
    )
    assert got == [1, 4]


def test_both_kinds_of_toast_carry_what_they_are_about():
    plain = _between(STATUS, "function toast(message", "\n}\n")
    assert "Object.assign(note, { about, info" in plain
    assert "about: opts.about }" in _between(STATUS, "function toastAction(message", "\n}\n")


def test_a_document_that_saved_takes_its_failure_down():
    save = frontend_text("documents-save.js")
    body = _between(save, "async function docSaveOnce(", "\n  }\n" if "\n  }\n" in save else "\n}\n")
    done, failed = body.split("catch (error)", 1)
    assert 'toast.over("doc-save")' in done
    assert 'about: "doc-save"' in save
    #: Before "typed during the request" returns: that text is newer, the failure is still over.
    assert done.index('toast.over("doc-save")') < done.index("docEditSeq !== seqAtStart")


@pytest.mark.parametrize(
    ("file", "said", "over"),
    [
        ("library-ocr-correct.js", 'about: "ocr-corrections"', 'toast.over("ocr-corrections")'),
        ("lan-watch.js", "about: `lan-device:${device.id}`", "toast.over(`lan-device:${id}`)"),
        ("lan-watch.js", 'about: "lan-off"', 'toast.over("lan-off")'),
        ("dash-hero.js", 'about: "greeting"', 'toast.over("greeting")'),
        ("dash-hero.js", 'about: "clock-look"', 'toast.over("clock-look")'),
        ("graph-canvas-select.js", 'about: "pins"', 'toast.over("pins")'),
    ],
)
def test_every_other_notice_that_can_come_true_later_is_taken_down(file, said, over):
    source = frontend_text(file)
    assert said in source and over in source


def test_trying_the_corrections_again_says_so_when_it_fails_again():
    body = _between(frontend_text("library-ocr-correct.js"), "function ocrLeaveCorrections(", "ocrUi.galleryStale")
    assert '"Try again", () => ocrLeaveCorrections(image)' in body
