"""Seeded full play of the staged debate (play.play with data "d01s"): 300 seeds over five carry sets, the simple
bot playing from the table only; plus a random-legal-move player over the same seeds that also plays from the bag.
Invariants after every round:

* no link lands from off the table: a link's stage is its claim's stage, or the final stage (all open);
* one evidence belongs to one stage (acts.table), so the source of a play is well defined;
* stage results follow the §16.6 table;
* no break and no reverse break before the final stage;
* at most round_limit normal rounds; an endgame / §7.5 round may follow the last one (§16.2, 0.7.1);
* the debate always terminates.
"""

import random

import pytest

from sherefox_ref.v2 import known as K
from sherefox_ref.v2.data import load_chapter
from sherefox_ref.v2.legal import legal_moves
from sherefox_ref.v2.model import (
    CATCH, PA, RES_HELD, RES_PENDING, RES_WON_LINKS, RES_WON_THESIS, Loadout, initial_state,
)
from sherefox_ref.v2.play import play
from sherefox_ref.v2.policy import RngChooser, decide
from sherefox_ref.v2.resolve import resolve_round
from sherefox_ref.v2.rng import DebateRng

CH = load_chapter("d01s")
A = CH.acts
NOTES = ("PN1", "PN2", "PN3", "PN4", "OBS01")
CARRY = {
    "full": Loadout(("E03", "E04", "E05", "E06", "E07", "E08", "E10", "E11"), ("A01", "A04"), NOTES),
    "psych": Loadout(("E02", "E03", "E04", "E06", "E08", "E09", "E10", "P1"), ("A02",), ("PN3", "OBS01")),
    "min": Loadout(("E03", "E08", "E11"), (), ()),
    "clock": Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E12"), ("A01", "A02"), NOTES),
    "liars": Loadout(("E02", "E04", "E09", "E10", "E11", "E12"), ("A04",), ("PN4",)),
}
SEEDS = 60  # x 5 carry sets = 300 seeded debates


def test_every_evidence_belongs_to_one_stage():
    assert set(A.ev_stage) == set(CH.evidence)
    assert all(c.evidence is not None or c.id in A.claim_stage for c in CH.claims.values())


def check_round(before, after, ev):
    final = A.final
    for n in after.player_chain:
        if not n.claim.startswith(CATCH):
            assert n.stage in (K.claim_stage(CH, n.claim), final), (n.claim, n.stage)
    for e in ev:
        k = e["kind"]
        if k in ("ronpa", "reverse_ronpa"):
            assert before.in_final(), e
        if k == "claim_land":
            assert e["stage"] == final or K.claim_stage(CH, e["claim"]) == e["stage"] or e["claim"].startswith(CATCH)
        if k == "stage_end":
            st = e["stage"]
            th = A.thesis(st)
            down = any(x["kind"] in ("claim_cut", "claim_dismantle") and x["card"] == th for x in ev) \
                or before.pend_down
            res = after.stage_result[st - 1]
            if res == RES_WON_THESIS:
                assert down
            else:
                assert not down and before.stage_round + 1 == before.stage_limit
                assert (res == RES_WON_LINKS) == (after.links_from(st) >= A.win_links)
                assert res in (RES_WON_LINKS, RES_HELD)
            assert after.stages_won == sum(r in (RES_WON_THESIS, RES_WON_LINKS) for r in after.stage_result)
    for i, r in enumerate(after.stage_result, 1):
        assert (r == RES_PENDING) == (after.stage <= i)


def check_debate(states, evs):
    assert states[-1].outcome is not None
    normal = sum(1 for s in states[:-1] if not s.endgame and not s.player_locked)
    assert normal <= A.round_limit
    assert len(states) - 1 <= A.round_limit + 1
    for b, a, ev in zip(states, states[1:], evs):
        check_round(b, a, ev)


@pytest.mark.parametrize("carry", list(CARRY))
def test_seeded_bot_play(carry):
    lo = CARRY[carry]
    outcomes = set()
    for seed in range(SEEDS):
        states = []
        tr = play(lo, seed, data="d01s", entry="lost" if seed % 3 == 0 else "won", states=states)
        evs = [r["events"] for r in tr[1:]]
        check_debate(states, evs)
        # the bot never plays from the bag
        assert not any(e["kind"] in ("claim_noted", "claim_blocked") for ev in evs for e in ev)
        outcomes.add(states[-1].outcome)
    assert outcomes  # every debate ended


@pytest.mark.parametrize("carry", list(CARRY))
def test_seeded_random_play(carry):
    lo = CARRY[carry]
    seen = set()
    for seed in range(SEEDS):
        rnd = random.Random(seed)
        chooser = RngChooser(DebateRng(seed))
        s = initial_state(lo, CH, "lost" if seed % 3 == 0 else "won")
        states, evs = [s], []
        for _ in range(40):
            if s.outcome:
                break
            d = decide(s, chooser)
            moves = legal_moves(s)
            pa = moves[rnd.randrange(len(moves))]
            s, ev = resolve_round(s, pa, d.action)
            states.append(s)
            evs.append(ev)
            seen.update(e["kind"] for e in ev)
        check_debate(states, evs)
    if carry == "full":
        assert {"claim_noted", "claim_blocked", "recall_land", "stage_end"} <= seen
