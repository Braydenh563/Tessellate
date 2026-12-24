"""Source text: deep audit ux 2026-12-19 UX-16 (L-ui-modernisation-492). With
no model server answering, Settings, Models said "Nothing answered at <url>"
while Ask's hover said "Ollama is not answering at <url>": the same cause in
two sentences. The banners already share one builder (renderAiOfflineNotice)
and one shape ("No model needed: ... Connect one for ..."); the exact cause
now reads the same wherever it is shown."""

import re
from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]


def _ask_cause():
    js = app_js_text()
    body = js[js.index("function askAiOffCause("):]
    return body[: body.index("\n  }\n")]


def test_ask_names_an_unanswering_server_as_settings_does():
    routes = (ROOT / "src/tessellate/api/routes_models.py").read_text()
    assert "Nothing answered at {ollama.base_url}." in routes
    body = _ask_cause()
    assert "Nothing answered at ${s.base_url}." in body
    assert "is not answering at" not in body


def test_every_banner_line_has_the_one_shape():
    js = app_js_text()
    lines = re.findall(r'renderAiOfflineNotice\(\s*document\.getElementById\("[\w-]+"\),\s*"([^"]+)"', js)
    assert len(lines) >= 4
    for line in lines:
        assert line.startswith("No model needed: ") and ". Connect one " in line, line
