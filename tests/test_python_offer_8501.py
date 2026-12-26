"""Source text: where the offer sits and what it remembers are page state no test here can render; the detector runs in node.

A document that holds Python is offered as Python once (L-documents-8501)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OFFER = (ROOT / "frontend" / "js" / "documents-file-kind.js").read_text(encoding="utf-8").split("Offered as Python, once")[1]
PURE = OFFER.split("// DOC-PYTHON-PURE-START")[1].split("// DOC-PYTHON-PURE-END")[0]

PYTHON = {
    "a script": "import math\n\ndef area(r):\n    return math.pi * r ** 2\n\nfor r in (1, 2):\n    print(r, area(r))\n",
    "a class": 'class Bed:\n    """Holds a bed.\n\n    Any prose at all in here."""\n\n    width: int = 3\n\n    def area(self) -> int:\n        return self.width * 2\n',
    "typed quickly": "total = 0\nfor n in range(3):\n    total += n  # add it up\nprint(total)\n",
    "a comment first": "# the shed budget\nfrom decimal import Decimal\ncosts = [\n    Decimal(\"3.50\"),\n    Decimal(\"9\"),\n]\nprint(sum(costs))\n",
}
NOT_PYTHON = {
    "nothing": "",
    "one line": "print(1)",
    "prose that says import": "Import the tax papers.\nFor a while it rained, and then:\nPack the car.\n",
    "prose with a fenced block": "How to run it:\n\n```python\nimport os\nprint(os.name)\n```\n\nThen stop.\n",
    "a note with one snippet": "Try this at home and tell me.\nprint(1)\nIt worked for me on the laptop.\n",
    "headings and a list": "# Beds\n\n- soil\n- slugs\n\n## Else:\n",
    "JavaScript": "import x from 'y';\nconst a = 1;\nfunction go() {\n  return a;\n}\n",
    "settings": "[tool]\nname = \"x\"\nsize = 3\n",
    "sums in a budget": "rent = 400\nfood = 90\n",
}


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("kind", [*PYTHON, *NOT_PYTHON])
def test_only_a_page_that_is_python_is_offered(kind):
    text = PYTHON.get(kind, NOT_PYTHON.get(kind))
    script = f"{PURE}\nconsole.log(docHoldsPython({json.dumps(text)}));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == str(kind in PYTHON).lower()


def test_either_answer_is_kept_and_the_change_is_the_type_menus_own():
    assert OFFER.count("answered(currentDoc.id);") == 2
    assert "asked().includes(doc.id)" in OFFER
    assert 'docTypeState.choose("py")' in OFFER, "the file type menu's change, with its Undo"


def test_the_offer_looks_when_a_document_opens_or_saves_not_at_a_key():
    assert 'addEventListener("doc-shown", look)' in OFFER
    assert 'addEventListener("doc-saved", look)' in OFFER
    assert "keyup" not in OFFER and "input" not in OFFER
