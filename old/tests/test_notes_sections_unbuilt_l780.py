"""L-general-780: Questions, Goals and Tasks are templates inside the Notes surface.

Each is built when its section is first shown (or its first id is asked for), not with the Notes page: 87 elements
fewer on a Notes pane nobody has taken to those sections. A switch must not ask `$` for a section it is hiding, or
the first Notes switch builds all three anyway.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text, index_html_text

SECTIONS = {"questions": "notesQuestions", "goals": "notesGoals", "tasks": "notesTasks", "promises": "notesPromises"}


def test_each_section_is_a_nested_template_of_the_notes_surface():
    index = index_html_text()  # the conftest reads the surface scripts as templates
    head = re.search(r'<template data-surface="notes"([^>]*)>', index)
    assert head, "the notes surface script"
    nests = re.search(r'data-nests="([^"]*)"', head.group(1))
    assert nests and set(SECTIONS.values()) <= set(nests.group(1).split())
    for section, name in SECTIONS.items():
        assert re.search(rf'<template data-surface="{name}">\s*<section class="card hidden" id="{section}"', index), name


def test_hiding_a_section_does_not_build_it():
    text = frontend_text("navigation-tabs.js")
    loop = text[text.index("for (const id of NOTES_SECTIONS) {") :][:400]
    assert 'id === wanted ? $(id) : document.getElementById(id)' in loop
