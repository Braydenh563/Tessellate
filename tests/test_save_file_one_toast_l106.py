"""Source text: the toast follows a browser download, which no node test performs; the single call site is what is kept.

L-graph-106 (deep audit graph 2026-12-19, G-10): Export as PNG said the same
thing twice, "Downloaded graph.png to your browser's downloads." from `saveFile`
and then "Graph exported as PNG." from its caller. `saveFile` is the one voice
for a saved file: it names the file and where it went, records the notification,
and on a failure says so and returns null, so a caller's "exported" after it was
a repeat at best and untrue at worst."""

import re
from pathlib import Path
from tests._js_run import function, run

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_no_caller_repeats_the_save_with_an_exported_toast():
    repeats = []
    for path in sorted(JS.glob("*.js")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for n, line in enumerate(lines[:-1]):
            if "await saveFile(" in line and re.search(r'^\s*toast\("[^"]*\bexported\b[^"]*"\);', lines[n + 1]):
                repeats.append(f"{path.name}:{n + 2}")
    assert not repeats, repeats


def test_save_file_itself_confirms_on_both_paths():
    """One toast and one record each: the folder on the desktop, the browser's downloads elsewhere, the reason on a failure."""
    stands = """let desktop = true, fails = false; const toasts = [], records = [], fetched = [];
      const desktopShell = async () => desktop, blobToBase64 = async () => "", downloadBlob = (b, name) => fetched.push(name);
      const apiJson = async () => { if (fails) throw new Error("disk full"); return { path: "/out/a.png", filename: "a.png" }; };
      const toast = (words) => toasts.push(words), toastAction = (words) => toasts.push(words), 
        voiceLine = (kind, words, why) => [kind, words, why].filter(Boolean).join(": ");
      const recordNotification = (n) => records.push(n.title), renderExportsList = () => {};"""
    source = function("skills.js", "saveFile") + "\n" + function("skills.js", "saveFile.tell")
    toasts, records, fetched, failed = run(source, stands, """await saveFile("a.png", 1); desktop = false; await saveFile("b.png", 1);
      desktop = fails = true; const failed = await saveFile("c.png", 1); return [toasts, records, fetched, failed];""")
    assert len(toasts) == 3 and "/out/a.png" in toasts[0] and "b.png" in toasts[1] and toasts[2].startswith("failed") and "disk full" in toasts[2]
    assert len(records) == 2 and fetched == ["b.png"] and failed is None
