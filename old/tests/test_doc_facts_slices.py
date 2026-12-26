"""The pause after typing hands out the document's facts one idle slice at a time.

Measured on hub head b5c9a9118 (a 456,000-character JS file, 4x CPU, load 3 to 6): the one long
task in the 2.5 s after typing was always `runDocFacts` from its idle callback, 107 to 148 ms
here and 196 to 235 ms on the hub's busier machine (cap 170 in test_code_perf_live_c.py). Stats,
outline, counts, comments and properties each walk the whole text; run in one callback they are
one task. Each now has its own idle callback, and a key withdraws whatever is left (DX1).
"""

from tests.test_doc_typing_dx1 import _facts_harness, _node, needs_node


@needs_node
def test_each_fact_has_its_own_idle_slice():
    got = _node(
        _facts_harness(
            """
(async () => {
  scheduleDocFacts();
  await wait(160);
  const at = queue.findIndex(Boolean);
  const fn = queue[at];
  queue[at] = null;
  fn();
  const first = calls.slice();
  const queued = queue.filter(Boolean).length;
  scheduleDocFacts();
  const afterKey = queue.filter(Boolean).length;
  console.log(JSON.stringify({ first, queued, afterKey }));
})();
"""
        )
    )
    assert got["first"] == ["Stats"], got
    assert got["queued"] == 1, "the next fact waits for its own idle moment"
    assert got["afterKey"] == 0, "a key withdraws the facts still waiting"


@needs_node
def test_a_direct_call_still_draws_everything_at_once():
    got = _node(_facts_harness("runDocFacts();\nconsole.log(JSON.stringify({ calls, queued: queue.length }));"))
    assert got["calls"] == ["Stats", "Outline", "Counts", "Comments", "Properties"]
    assert got["queued"] == 0
