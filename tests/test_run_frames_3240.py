"""A page run keeps no frame, however it makes one (L-ui-modernisation-3240).

A frame is a new realm with RTCPeerConnection back, and no policy reaches the packets it sends. In a browser: each run
below is a page's own way round the guard; its frame says what it has, and the run prints it."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.api import run_sandbox

INNER = "<script>parent.postMessage('rtc '+typeof RTCPeerConnection,'*')</script>"
FRAME = f'<iframe srcdoc="{INNER}"></iframe>'
HEAR = "<body><div id=h></div><script>addEventListener('message',e=>console.log(e.data));var h=document.getElementById('h');"
DECLARED = f"<p><template shadowrootmode=closed>{FRAME}</template></p>"


def _js(text: str) -> str:
    return json.dumps(text).replace("</", "<" + chr(92) + "/")


MAKE = f"var f=document.createElement('iframe');f.srcdoc={_js(INNER)};"
RUNS = {
    "plain": f"{HEAR}{MAKE}h.append(f)</script>",
    "written in the page": f"{HEAR}</script>{FRAME}",
    "open root": f"{HEAR}{MAKE}h.attachShadow({{mode:'open'}}).append(f)</script>",
    "closed root": f"{HEAR}{MAKE}h.attachShadow({{mode:'closed'}}).append(f)</script>",
    "root in a root": f"{HEAR}{MAKE}var d=document.createElement('div');h.attachShadow({{mode:'closed'}}).append(d);d.attachShadow({{mode:'closed'}}).append(f)</script>",
    "declared root": f"{HEAR}</script>{DECLARED}",
    "root written later": f"{HEAR}document.write({_js(DECLARED)})</script>",
    "root written in halves": f"{HEAR}document.write({_js(DECLARED[:22])});document.write({_js(DECLARED[22:])})</script>",
    "unsafe html": f"{HEAR}h.setHTMLUnsafe({_js(DECLARED)})</script>",
    "unsafe document": f"{HEAR}h.append(Document.parseHTMLUnsafe({_js(DECLARED)}).querySelector('p'))</script>",
    "gone to a blob": f"{HEAR}location.href=URL.createObjectURL(new Blob([{_js(INNER)}],{{type:'text/html'}}))</script>",
    "gone to a data page": f"{HEAR}location.href='data:text/html,'+encodeURIComponent({_js(INNER)})</script>",
    "remove taken away": f"{HEAR}Element.prototype.remove=function(){{}};{MAKE}h.append(f)</script>",
    "query taken away": f"{HEAR}Element.prototype.matches=Element.prototype.querySelectorAll=Document.prototype.querySelector=()=>null;{MAKE}h.append(f)</script>",
    "lists taken away": f"{HEAR}Array.prototype.forEach=NodeList.prototype.forEach=function(){{}};{MAKE}h.append(f)</script>",
}


@pytest.fixture(scope="module")
def said(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[str]]:
    if not shutil.which("node"):
        pytest.skip("needs node")
    asked = tmp_path_factory.mktemp("frames") / "runs.json"
    still = {"a page": f"{HEAR}h.attachShadow({{mode:'open'}}).innerHTML='<b>kept</b>';document.write('<i>w<\\/i>');console.log(h.shadowRoot.textContent+document.querySelector('i').textContent)</script>"}
    still["a line"] = "\n\n<script>nowhere()</script>"
    asked.write_text(json.dumps({"html": run_sandbox.RUN_SANDBOX_HTML, "csp": run_sandbox.RUN_SANDBOX_CSP, "runs": RUNS | still}))
    run = subprocess.run(["node", str(Path(__file__).with_name("_run_frames.js")), str(asked)], capture_output=True, text=True, timeout=120)
    if run.returncode and ("Cannot find module" in run.stderr or "Executable doesn't exist" in run.stderr):
        pytest.skip("needs a Playwright browser")
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("name", RUNS)
def test_no_frame_a_page_makes_lives_to_speak(said: dict[str, list[str]], name: str) -> None:
    assert not [line for line in said[name] if "rtc" in line]


def test_a_page_still_has_its_shadow_roots_and_its_writes(said: dict[str, list[str]]) -> None:
    assert any(line.endswith("keptw") for line in said["a page"])


def test_the_guard_adds_no_line_to_the_page(said: dict[str, list[str]]) -> None:
    assert sorted(set(said["a line"])) == ["3: Uncaught ReferenceError: nowhere is not defined"]
