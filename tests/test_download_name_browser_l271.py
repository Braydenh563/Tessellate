"""Source text: the browser's file-name reader is JavaScript; the test runs the function in node on real server headers (L-documents-271)."""

from tessellate.api.downloads import attachment_headers


def test_the_browser_reads_the_utf8_name_not_the_ascii_fallback():
    """L-documents-271: "Résumé 2026" saved as `Rsum-2026.md` because the client read only `filename=`."""
    import json
    import re
    import subprocess
    from pathlib import Path

    src = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "skills.js").read_text(encoding="utf-8")
    fn = re.search(r"function dispositionName\(disposition\) \{.*?\n\}\n", src, re.S).group(0)
    for name in ("Résumé 2026.md", "日本語 notes.md", "Plain.md"):
        header = attachment_headers(name)["Content-Disposition"]
        out = subprocess.run(
            ["node", "-e", fn + "console.log(JSON.stringify(dispositionName(process.argv[1])))", header],
            capture_output=True, text=True, check=True,
        ).stdout
        assert json.loads(out) == name
    #: Every download goes through the one that reads it, a document's exports included.
    assert "saveFile(dispositionName(response.headers" in src
    ops = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "documents-export-ops.js").read_text(encoding="utf-8")
    assert "await saveFromApi(`/documents/${currentDoc.id}/${path}`, fallbackName, request)" in ops
