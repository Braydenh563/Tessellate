"""The installed app is a share target, and what is shared lands in Capture.

UI_MODERNISATION_PLAN Phase 11 item 5, "upload from the share sheet". The
manifest declared the GET form (no service worker, and the query survives
the lock screen); since L-ui-modernisation-7 it declares the POST form, the
one that carries an image, and the service worker turns the post back into
that same query (tests/test_pwa_shell.py drives it). app.js takes the
parameters once the entries have loaded. The suite cannot open a share sheet; it can hold the two
halves to the same three names, which is the one way this silently breaks.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "frontend" / "manifest.webmanifest"
def test_the_manifest_declares_the_post_share_target_with_images():
    """The intent moved (L-ui-modernisation-7): the GET form cannot carry a
    file, so the share target is the POST form, answered by the worker."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    target = manifest["share_target"]
    assert target["method"] == "POST" and target["enctype"] == "multipart/form-data"
    assert target["action"] == "/share-target"
    params = target["params"]
    assert {k: params[k] for k in ("title", "text", "url")} == {"title": "share_title", "text": "share_text", "url": "share_url"}
    assert params["files"] == [{"name": "share_files", "accept": ["image/*"]}]
    worker = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert f'const SHARE_PATH = "{target["action"]}";' in worker, "the worker answers the action the manifest names"


def test_the_app_reads_exactly_the_names_the_manifest_sends():
    app = app_js_text()
    intake = (ROOT / "frontend" / "js" / "shared-intake.js").read_text(encoding="utf-8")
    declared = re.search(r"const SHARE_PARAMS = \[([^\]]*)\]", intake)
    assert declared, "SHARE_PARAMS is missing from shared-intake.js"
    names = set(re.findall(r'"([^"]+)"', declared.group(1)))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    params = manifest["share_target"]["params"]
    assert names == {params["title"], params["text"], params["url"]}
    assert f'const SHARE_FILES = "{params["files"][0]["name"]}";' in intake
    worker = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert 'const SHARE_CACHE = "tessellate-shared";' in worker and 'const SHARE_CACHE = "tessellate-shared";' in intake
    assert "takeSharedIntake" in app[app.index("function startApp()") :], "the intake is not a boot step"
    assert "history.replaceState" in intake[intake.index("function takeSharedIntake()") :][:1600], (
        "the query must be cleared, or a reload shares it again"
    )


def test_the_manifest_has_no_em_dash():
    assert "\u2014" not in MANIFEST.read_text(encoding="utf-8")
