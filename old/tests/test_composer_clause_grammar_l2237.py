"""L-chat-2237 C-01: a task clause whose verb takes a particle keeps its phrase."""
import pytest

from tessellate.ai import composer_digest_lines as lines


@pytest.mark.parametrize("body,said", [
    ("Write about sourdough", "you planned to write about sourdough"),
    ("Study for the exam by Monday", "you planned to study for the exam by Monday"),
    ("Write up the report", "you planned to write up the report"),
])
def test_a_particle_verb_is_not_a_set_task(body, said):
    assert lines._clause(body, "plain", 0, True) == said


def test_a_plain_task_is_still_set():
    assert lines._clause("Read Flour Water Salt Yeast", "plain", 0, True) == "you gave yourself Flour Water Salt Yeast to read"
