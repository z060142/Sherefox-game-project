"""Cross-check against the designers' forced-move traces of the staged debate.

Source: design repo commit daf4b61, v2/sim/traces/acts_0_7_1.json (rules 0.7.1, traces made with data b80cdc8), copied
byte-identical to tests/data/acts_0_7_1.json (README.md next to it). Replay and comparison: tests/acts_sim_traces.py
(run it as a script for the advisory table of credibilities, psych values and stances).

Strict: every strict field must match, except the differences listed in KNOWN (the simulation reading a core rule
differently from the rules text; none since daf4b61, where T5 and T7 were renewed). KNOWN must match exactly, so a
new difference or a fixed one fails the test.
"""

import pytest

from acts_sim_traces import SOURCE_COMMIT, load, replay, strict_diffs

KNOWN: dict = {}  # daf4b61: the simulation now agrees with the model on every strict field
TRACES = load()


def test_source_commit_recorded():
    assert SOURCE_COMMIT == "daf4b61" and len(TRACES) == 11


@pytest.mark.parametrize("t", TRACES, ids=[t["id"] for t in TRACES])
def test_trace_strict(t):
    rp = replay(t)
    assert rp["error"] is None, rp["error"]
    assert strict_diffs(t, rp) == KNOWN.get(t["id"], [])
