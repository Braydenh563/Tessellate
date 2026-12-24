"""Source text: one function is cut out of the shipped JS and run in node, to see when its line turns a ring."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _render(status: dict) -> dict:
    src = app_js_text()
    start = src.index("function renderSearchEngineHealth(")
    body = src[start : src.index("\n}\n", start) + 2]
    script = (
        "const el = {textContent: '', className: ''};"
        "const $ = () => el;"
        "const nounCount = (n, w) => `${n} ${w}`;"
        "let ring = false;"
        "const setLabel = (node, text) => { ring = text.startsWith('ph:spin '); node.textContent = text; };"
        f"{body}\nrenderSearchEngineHealth({json.dumps(status)});"
        "process.stdout.write(JSON.stringify({ring, className: el.className}));"
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@needs_node
def test_a_download_nobody_has_allowed_is_not_a_wait():
    line = _render({"embedding_ready": False, "semantic_off": True})
    assert line["ring"] is False
    assert "busy" not in line["className"]


@needs_node
def test_a_model_warming_up_still_shows_the_ring():
    line = _render({"embedding_ready": False, "embedding_warming": True})
    assert line == {"ring": True, "className": "status busy"}
