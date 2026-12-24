"""Cross-check against the designers' forced-move traces of the staged debate.

Source: design repo commit da641c6, v2/sim/traces/acts_0_7_1.json (rules 0.7.1, data b80cdc8), copied
byte-identical to tests/data/acts_0_7_1.json (README.md next to it). Replay and comparison: tests/acts_sim_traces.py
(run it as a script for the advisory table of credibilities, psych values and stances).

Strict: every strict field must match, except the differences listed in KNOWN, which are the simulation reading a
core rule differently from the rules text (the model follows the text; each is reported). KNOWN must match exactly,
so a new difference or a fixed one fails the test.
"""

import pytest

from acts_sim_traces import SOURCE_COMMIT, load, replay, strict_diffs

KNOWN = {
    # §7.3 / §7.4: only a break destroys his chain ("對手的推理鏈全毀" is the 論破 effect); entering the endgame
    # from zero keeps it. The simulation clears his chain on any endgame.
    "T5": [("T5", 14, "opp_chain", [], ["L2", "F2", "L1", "L3", "F3"])],
    # §15 (rules 0.6) / §6.2: a 周旋 re-raises "the card knocked down LAST round" first, else the oldest. In round 8
    # L1 was knocked in round 7 and L2 in round 8 itself: the model re-raises L1; the simulation takes the most
    # recent knock (L2, this round).
    "T7": [("T7", r, "opp_hand", a, b) for r, a, b in (
        (8, ["L3", "L4", "L5", "F1", "F3", "U2", "L2"], ["L3", "L4", "L5", "F1", "F3", "U2", "L1"]),
        (9, ["L3", "L4", "L5", "F1", "U2", "L2"], ["L3", "L4", "L5", "F1", "U2", "L1"]),
        (10, ["L4", "L5", "F1", "U2", "L2"], ["L4", "L5", "F1", "U2", "L1"]),
        (11, ["L4", "L5", "F1", "U2", "L2", "L3"], ["L4", "L5", "F1", "U2", "L1", "L2"]),
        (12, ["L4", "L5", "F1", "U2", "L2", "L3"], ["L4", "L5", "F1", "U2", "L1", "L2"]),
        (13, ["L4", "L5", "F1", "U2", "L2", "L3", "L1"], ["L4", "L5", "F1", "U2", "L1", "L2", "L3"]),
        (14, ["L4", "L5", "F1", "U2", "L2", "L3", "L1"], ["L4", "L5", "F1", "U2", "L1", "L2", "L3"]),
        (15, ["L4", "L5", "F1", "U2", "L2", "L3", "L1"], ["L4", "L5", "F1", "U2", "L1", "L2", "L3"]),
        (16, ["L4", "L5", "F1", "U2", "L2", "L3", "L1"], ["L4", "L5", "F1", "U2", "L1", "L2", "L3"]))],
}
TRACES = load()


def test_source_commit_recorded():
    assert SOURCE_COMMIT == "da641c6" and len(TRACES) == 11


@pytest.mark.parametrize("t", TRACES, ids=[t["id"] for t in TRACES])
def test_trace_strict(t):
    rp = replay(t)
    assert rp["error"] is None, rp["error"]
    assert strict_diffs(t, rp) == KNOWN.get(t["id"], [])
