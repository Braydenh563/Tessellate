"""`![[Site visit#^drain]]` draws that one block and `#Drainage` that section, where it drew the whole note; a block's own
address (` ^drain`) is never shown as words."""

from tests._js_run import function, run

NOTE = "---\nstatus: open\n---\n# Site visit\n\nMet Tom.\n\n## Drainage\nThe drain runs under\nthe back step. ^drain\n\n- one\n- two ^second\n\n### Depth\n1.2 m\n\n## Wiring\nx ^2 and 32 A\n\n| a |\n|---|\n\n^table\n"


def _parts(*names):
    source = "\n".join(
        function(file, name) for file, name in (("shell-reminders.js", "stripFrontmatter"), ("shell-reminders.js", "stripBlockIds"), ("notes-list-late.js", "noteSection"))
    )
    return run(source, f"const note = {NOTE!r};", f"return {list(names)!r}.map((n) => noteSection(note, n));")


def test_a_block_is_that_block_and_a_heading_is_its_section():
    drain, second, table, section, gone = _parts("^drain", "^second", "^table", "drainage", "^nothing")
    assert drain == "The drain runs under\nthe back step."
    assert second == "- two"
    assert table == "| a |\n|---|"
    assert section.startswith("## Drainage\nThe drain") and section.endswith("### Depth\n1.2 m"), "a smaller heading is inside it"
    assert gone is None


def test_the_whole_note_has_no_property_block_and_no_addresses():
    whole = _parts("")[0]
    assert whole.lstrip().startswith("# Site visit") and "^drain" not in whole and "x ^2 and 32 A" in whole


def test_code_keeps_its_carets():
    source = function("shell-reminders.js", "stripBlockIds")
    assert run(source, "", "return stripBlockIds('```\\na ^bc\\n```\\nd ^ef');") == "```\na ^bc\n```\nd"


def test_a_one_line_preview_reads_an_embedded_part_and_marked_words_as_words():
    """The import preview read "A lone embed: !Site visit#Wiring" and "not quartz ==decided"."""
    from tessellate.search.plain_line import plain_line

    assert plain_line("A lone embed:\n\n![[Site visit#Wiring]]") == "A lone embed: Site visit#Wiring"
    assert plain_line("Oak, not quartz ==decided on Tuesday==, a == b and x==y==z") == "Oak, not quartz decided on Tuesday, a == b and x==y==z"
    assert plain_line("`==kept==`") == "==kept=="
