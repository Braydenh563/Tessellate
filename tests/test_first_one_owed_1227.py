"""A promise's row in a list ("**Mum**: drive her, from 5 November") is the job it says, so "tick the first one" ticks it; it was
read back as the task "Mum", which two jobs name, and Chat asked which."""

from __future__ import annotations

import pytest

from tessellate.ai import task_acts


@pytest.mark.parametrize(("row", "item"), [
    ("- **Mum**: drive her, from 5 November ([Hospital](#/notes/6))", "Mum drive her"),
    ("- **Raj and Priya**: send the draft, was due 3 November ([Call](#/notes/7))", "Raj and Priya send the draft"),
    ("- Drive her, from 5 November, up again on 8 November ([Hospital](#/notes/6))", "Drive her"),
    ("- Send two studies, one short, likely by Friday 6 March ([Call](#/notes/7))", "Send two studies, one short"),
    ("- [ ] catch the train, from Leeds", "catch the train, from Leeds"),
    ("- [ ] **oat milk**", "oat milk"),
    ("- Pay the deposit (4 December, 9am)", "Pay the deposit"),
])
def test_a_row_is_read_back_as_the_job_it_says(row, item):
    assert task_acts.items_in(row) == [item]
