"""The owner, 2026-12-24: "the weekly digest in the widget ... is instantly cleared when I switch tabs". A digest is
kept for the seven days it is about, whoever wrote it, per space; one the model broke off is not."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")


def _run(body: str):
    js = frontend_text("dashboard.js")
    part = js[js.index('const DIGEST_KEY = "digestCache"') : js.index("//: `streamDigest.source` is the caption")]
    script = f"""
let now = Date.UTC(2026, 11, 24, 0, 30), space = "home", store = {{}}, said = {{}};
Date.now = () => now;
const activeSpaceId = () => space;
const prefs = {{ json: (k, f) => (k in store ? JSON.parse(store[k]) : f), set: (k, v) => (store[k] = v) }};
async function streamDigest() {{ streamDigest.source = said.source || ""; return {{ text: said.text, cacheable: said.cacheable }}; }}
{part}
(async () => {{ const out = []; {body} console.log(JSON.stringify(out)); }})();"""
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_a_week_written_with_no_model_stays_for_its_seven_days():
    kept = _run("""
      said = { text: "You wrote one note.", source: "Your notes, no AI", cacheable: false };
      await generateDigest();
      out.push(loadDigestCache()?.text, loadDigestCache()?.source);
      now += 6.9 * 86400000; out.push(!!loadDigestCache());
      now += 0.2 * 86400000; out.push(!!loadDigestCache());""")
    assert kept == ["You wrote one note.", "Your notes, no AI", True, False]


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_each_space_keeps_its_own_and_a_broken_one_is_not_kept():
    kept = _run("""
      said = { text: "Home week.", cacheable: true }; await generateDigest();
      space = "work"; out.push(loadDigestCache());
      said = { text: "Half a", cacheable: false }; await generateDigest(); out.push(loadDigestCache());
      said = { text: "Work week.", cacheable: true }; await generateDigest(); out.push(loadDigestCache().text);
      space = "home"; out.push(loadDigestCache().text);""")
    assert kept == [None, None, "Work week.", "Home week."]


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_what_an_older_version_kept_is_passed_over():
    assert _run("""store.digestCache = JSON.stringify({ text: "old", date: "2026-12-24" }); out.push(loadDigestCache());
      said = { text: "New.", cacheable: true }; await generateDigest(); out.push(Object.keys(JSON.parse(store.digestCache)));""") == [None, ["home"]]
