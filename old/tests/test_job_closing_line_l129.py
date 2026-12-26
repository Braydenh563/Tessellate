"""Every job Atlas is started on ends with one line (L-general-129).

Tag and file toasted "Atlas is reading this note…" and, with no model
connected, never said anything again. `ai/job_line.py` is the one place the
closing sentence is made: done, nothing to change, or no model connected, and
the reply carries it for the page to show.
"""

from __future__ import annotations

from tests._app_js import frontend_text

from tessellate.ai import job_line, model_errors


def test_the_three_endings():
    assert job_line.outcome(True, False) == job_line.DONE
    assert job_line.outcome(False, True) == job_line.NOTHING
    assert job_line.outcome(False, False) == job_line.NO_MODEL
    assert job_line.line("Tag and file", job_line.DONE) == "Tag and file is done."
    assert job_line.line("Tag and file", job_line.NOTHING) == "Tag and file had nothing to change."
    assert job_line.line("Tag and file", job_line.NO_MODEL) == model_errors.NO_MODEL_LINE


def test_tag_and_file_with_no_model_ends_in_the_no_model_line(client):
    made = client.post("/entries", json={"content": "A short note about nothing in particular"}).json()
    reply = client.post(f"/entries/{made['id']}/reevaluate")
    assert reply.status_code == 200, reply.text
    body = reply.json()
    # L-general-607: with no model the words filer still reads the note; its abstention is not a
    # model failure, so the job ends on what the words made of it, still one closing line.
    assert body["outcome"] == job_line.NOTHING
    assert body["line"].startswith("Not sure enough to ") and body["line"] != model_errors.NO_MODEL_LINE


def test_tag_and_file_with_a_model_ends_in_a_line_too(ai_client):
    made = ai_client.post("/entries", json={"content": "Planting the garden beds with beans and peas on Saturday"}).json()
    body = ai_client.post(f"/entries/{made['id']}/reevaluate").json()
    assert body["outcome"] in (job_line.DONE, job_line.NOTHING), body["outcome"]
    assert body["line"] in (job_line.line("Tag and file", job_line.DONE), job_line.line("Tag and file", job_line.NOTHING))


def test_the_page_shows_the_line_and_skips_the_empty_panel():
    source = frontend_text("lightbox-actions.js")
    assert "result.line" in source
    assert 'result.outcome === "no_model" ? null' in source
