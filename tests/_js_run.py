"""Run one function of a frontend file in node: the function as it is written, and stand-ins for what it calls.

What a source-text test that broke on a rewording becomes (L-general-3702):

    said = run(function("skills.js", "saveFile"), "const said = []; ...", "await saveFile('a.png', 1); return said;")
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def function(file: str, name: str, js: Path = JS) -> str:
    """The text of `name` in one file of frontend/js: a function, or `name = (...) => {`."""
    lines = (js / file).read_text(encoding="utf-8").split("\n")
    heads = (f"function {name}(", f"async function {name}(", f"{name} = ", f"const {name} = ")
    at = next(i for i, line in enumerate(lines) if line.lstrip().startswith(heads))
    indent = lines[at][: len(lines[at]) - len(lines[at].lstrip())]
    end = next(i for i in range(at, len(lines)) if lines[i] in (f"{indent}}}", f"{indent}}};")) if lines[at].endswith("{") else at
    return "\n".join(lines[at : end + 1])


def whole(file: str, js: Path = JS) -> str:
    """A small file run as it stands: one that is a single name and its helpers."""
    return (js / file).read_text(encoding="utf-8")


def run(source: str, stands: str, body: str) -> Any:
    """What `body` returns, run after the stand-ins and the source."""
    code = f"{stands}\n{source}\n(async () => {{ {body} }})().then((v) => console.log(JSON.stringify(v ?? null)));"
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout.splitlines()[-1])
