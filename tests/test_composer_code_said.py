"""Formulas, commands and styles are built from the columns, endings and states said (L-chat-8402, `composer_code_said`)."""

from __future__ import annotations

import datetime

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, TODAY)
    return made.text if made else ""


@pytest.mark.parametrize(
    ("question", "piece"),
    [
        ("excel formula to add up column B only where column A says food", '=SUMIF(A:A, "food", B:B)'),
        ("formula to total column D if column C is paid", '=SUMIF(C:C, "paid", D:D)'),
        ("in excel average column E where column B is over 100", '=AVERAGEIF(B:B, ">100", E:E)'),
        ("google sheets count how many times column A says yes", '=COUNTIF(A:A, "yes")'),
        ("in google sheets how do i count how many cells in C are not empty", "=COUNTA(C:C)"),
        ("excel how to count blank cells in column F", "=COUNTBLANK(F:F)"),
        ("excel formula for the highest number in column G", "=MAX(G:G)"),
        ("spreadsheet formula to add up B2 to B14", "=SUM(B2:B14)"),
        ("spreadsheet formula to join first name in A2 and last name in B2 with a space", '=A2&" "&B2'),
        ("excel combine C3 and D3 with a comma", '=C3&", "&D3'),
        ("excel formula to count cells greater than 50 in column D", '=COUNTIF(D:D, ">50")'),
        ("excel sum column B if column A is not refunded", '=SUMIF(A:A, "<>refunded", B:B)'),
        ("how do i add up a column in excel", "=SUM(B:B)"),
        ("css background colour light blue", "background-color: lightblue;"),
        ("excel formula for percentage change from B2 to C2", "=(C2-B2)/B2"),
        ("excel round B4 to 2 decimal places", "=ROUND(B4, 2)"),
        ("bash command to find all .log files older than 7 days", 'find . -type f -name "*.log" -mtime +7'),
        ("terminal command to list pdf files bigger than 20mb in my downloads folder", 'find ~/Downloads -type f -name "*.pdf" -size +20M'),
        ("linux delete .tmp files not modified in 2 weeks", 'find . -type f -name "*.tmp" -mtime +14 -delete'),
        ("css to make text go bold on hover", ".text:hover {\n  font-weight: bold;"),
        ("css make a button blue background when i hover over it", "button:hover {\n  background-color: blue;"),
        ("css remove the underline from links", "a {\n  text-decoration: none;"),
    ],
)
def test_the_piece_is_built_from_what_was_said(question, piece):
    assert piece in said(question), said(question)


@pytest.mark.parametrize(
    "question",
    ["what did i write about css hover", "find my notes about excel", "delete the log files note", "what is css", "how many notes about formula 1 do i have"],
)
def test_an_ask_that_names_no_piece_builds_none(question):
    text = said(question)
    assert not any(mark in text for mark in ("```bash\nfind", "```css\n.text", "Formula:\n\n```\n=")), text
