"""Source text: the redraw needs a browser and MathLive, so the test pins the source and runs the pure guard under node.

L-documents-182: MathLive draws what the TeX subset cannot and speaks every formula, loaded on the first formula.

The subset (documents-math.js, a boot script) stays small: it only asks `mathFieldLate` (math-field.js, the lazy
MathLive bundle) to finish a formula. The guard that decides whether MathLive's MathML is trustworthy is pure and run here."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
MATH = (JS / "documents-math.js").read_text(encoding="utf-8")
FIELD = (JS / "math-field.js").read_text(encoding="utf-8")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _guard(ml: str) -> bool:
    start = FIELD.index("function mathFieldReadable(")
    body = FIELD[start : FIELD.index("\n  }\n", start) + 4]
    script = f"{body}\nprocess.stdout.write(JSON.stringify(mathFieldReadable({json.dumps(ml)})));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


@needs_node
def test_mathml_with_an_error_node_or_a_leftover_command_is_not_trusted():
    assert _guard("<mi>ℒ</mi>") is True
    assert _guard("<mrow><merror></merror><mi>x</mi></mrow>") is False
    assert _guard("<mo >\\ket{b}</mo>") is False
    assert _guard("") is False


def test_the_boot_file_only_asks_and_the_lazy_bundle_does_the_work():
    assert "mathFieldConfigure?.late" in MATH and 'ensureModule("mathField")' in MATH
    assert "convertLatexToMathMl" not in MATH and "convertLatexToSpeakableText" not in MATH
    assert "convertLatexToMathMl" in FIELD and "convertLatexToSpeakableText" in FIELD
    assert "mathFieldConfigure.late = mathFieldLate" in FIELD


def test_a_drawn_formula_is_asked_about_once_it_is_built_and_keeps_its_number():
    assert "docMathLate(" in MATH.split("function docMathRender(")[1].split("function docMathNumbered")[0]
    #: Only the <math> element is swapped, so a numbered equation keeps its number beside it.
    assert 'node.querySelector("math")' in FIELD and "old.replaceWith(drawn)" in FIELD
