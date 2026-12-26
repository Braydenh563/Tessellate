"""Find a name declared twice in a JavaScript text a Python test builds (L-general-3701).

    python scripts/node_scripts.py [tests/test_x.py ...]    # every test file without names; exit 1 on a fault

Over a thousand test files write a script as a Python string and hand it to node. Two branches that each add the same
stub merge without a conflict, and the file then fails with "Identifier 'x' has already been declared" when it runs,
which was seen only in CI. Each string is parsed here, in one node process, and that one fault is reported: any other
syntax error may only mean the string is a piece of a script, or has places still to fill.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARSE = """
const vm = require("vm");
const said = [];
for (const [where, text] of JSON.parse(require("fs").readFileSync(0, "utf8"))) {
  try { new vm.Script(text); } catch (error) {
    if (/has already been declared/.test(error.message)) said.push(`${where}: ${error.message}`);
  }
}
process.stdout.write(JSON.stringify(said));
"""


def texts(source: str) -> list[tuple[int, str]]:
    """(line, text) of each string that declares something; a place filled at run time reads as `(0)`."""
    out = []
    inside: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.JoinedStr):
            inside |= {id(part) for part in ast.walk(node)}
            text = "".join(str(p.value) if isinstance(p, ast.Constant) else "(0)" for p in node.values)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in inside:
            text = node.value
        else:
            continue
        if text.count("const ") + text.count("let ") + text.count("class ") + text.count("function ") > 1:
            out.append((node.lineno, text))
    return out


def faults(files: list[Path]) -> list[str]:
    asked = [(f"{f.name}:{line}", text) for f in files for line, text in texts(f.read_text(encoding="utf-8"))]
    done = subprocess.run(["node", "-e", PARSE], input=json.dumps(asked), capture_output=True, text=True, check=True, timeout=120)
    return json.loads(done.stdout)


if __name__ == "__main__":
    found = faults([Path(a) for a in sys.argv[1:]] or sorted((ROOT / "tests").glob("*.py")))
    print("\n".join(found) or "node_scripts: no name declared twice in a script a test builds")
    sys.exit(1 if found else 0)
