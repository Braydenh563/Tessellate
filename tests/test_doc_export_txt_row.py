"""Download as .txt, and as Word, is a row of the document's menu, for prose pages only (L-general-8401)."""

from __future__ import annotations

import shutil

import pytest

from tests._js_run import function, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

PAGE = """
const hidden = {};
const $ = (id) => ({ classList: { toggle: (_c, on) => { hidden[id] = on; } } });
let code = false;
const docIsCodeFile = () => code;
"""


@pytest.mark.parametrize("ext, is_code, shown", [("md", False, True), ("py", True, False), ("csv", False, False), ("mmd", False, False)])
def test_the_row_is_for_a_prose_page(ext: str, is_code: bool, shown: bool) -> None:
    body = f"code = {str(is_code).lower()}; docSyncExportRows({{ ext: '{ext}' }}); return hidden['doc-export-txt'];"
    assert run(function("documents-file-kind.js", "docSyncExportRows"), PAGE, body) is not shown


@pytest.mark.parametrize("ext, is_code, shown", [("md", False, True), ("txt", False, True), ("py", True, False)])
def test_word_has_a_row_of_its_own(ext: str, is_code: bool, shown: bool) -> None:
    """A blind tester, 2026-12-27, looked for Word under "Print or export" last. One press, for every page of prose."""
    body = f"code = {str(is_code).lower()}; docSyncExportRows({{ ext: '{ext}' }}); return hidden['doc-export-word'];"
    assert run(function("documents-file-kind.js", "docSyncExportRows"), PAGE, body) is not shown
