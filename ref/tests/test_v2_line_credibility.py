"""A staged system line shows the credibilities as they are at its record, not at the end of the round (docs/flows.md
§4.12 E3; planner ruling on tests/check_d1s_fuzz.py's finding): an earlier line must not reveal a later lock at 1
(a break in the same round) or a later cost (a repeated 打迷糊仗 after his unfavourable fact).

The fixtures are two debates the staged UI fuzz played (its seeds P:8 and F:89), forced move by move: the round under
test and every round before it (the drama state of the playback depends on them).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import drama_sim as S  # noqa: E402

from sherefox_ref.v2 import entry as EN  # noqa: E402
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2.data import load_chapter  # noqa: E402
from sherefox_ref.v2.model import OA, PA, OpponentAction, PlayerAction, initial_state  # noqa: E402
from sherefox_ref.v2.resolve import debate_start_events, resolve_round  # noqa: E402

CH = load_chapter("d01s")


def P(kind, claim=None, target=None, guard=False):
    return PlayerAction(kind, claim, target, guard)


def O(kind, card=None):
    return OpponentAction(kind, card)


# P:8 (the psych carry set, entry won): round 11 argues 08A, both links land (34 -> his 71), then the chain break
# locks him at 1 in the same round
BREAK_AFTER_CLASH = (S.CARRY["psych"], ("ENT1", "ENT2", "ENT3"), (
    (P(PA.STALL, guard=True), O(OA.REBUT)), (P(PA.ARGUE, "01B"), O(OA.ATTACK, "F1")),
    (P(PA.ARGUE, "06B"), O(OA.ATTACK, "L2")), (P(PA.INTERCEPT, "W1A"), O(OA.REBUT)),
    (P(PA.ARGUE, "02A"), O(OA.ATTACK, "F2")), (P(PA.INTERCEPT, "03A"), O(OA.ATTACK, "L1")),
    (P(PA.STALL), O(OA.REBUT)), (P(PA.INTERCEPT, "08A"), O(OA.ATTACK, "L5")), (P(PA.STALL), O(OA.PARRY)),
    (P(PA.INTERCEPT, "04C"), O(OA.ATTACK, "L4")), (P(PA.ARGUE, "08A"), O(OA.FORCE, "P07"))))
# F:89 (the staged_debate row's carry set, entry lost): round 12 stalls again while he lands an unfavourable fact
# (no damage: she stays at 22), then the repeated stall costs her 3 (19)
COST_AFTER_SLIP = (RA.ROUTES["1"].loadout, ("ENT3", "ENT3", "ENT3"), (
    (P(PA.STALL, guard=True), O(OA.PARRY)), (P(PA.ARGUE, "06B"), O(OA.ATTACK, "L2")), (P(PA.STALL), O(OA.REBUT)),
    (P(PA.DISMANTLE, "06B", "L2"), O(OA.REBUT)), (P(PA.STALL), O(OA.ATTACK, "L1")),
    (P(PA.STALL), O(OA.ATTACK, "L5")), (P(PA.STALL), O(OA.REBUT)), (P(PA.DISMANTLE, "05B", "L5"), O(OA.FORCE, "F3")),
    (P(PA.STALL), O(OA.REBUT)), (P(PA.DISMANTLE, "08B", "F3"), O(OA.REBUT)), (P(PA.STALL), O(OA.REBUT)),
    (P(PA.STALL), O(OA.FORCE, "U1"))))


def last_round(fixture):
    """(state before, state after, the last round's steps) of the forced debate."""
    loadout, picks, moves = fixture
    entry = EN.play_answers(CH, picks)[0].result
    s = initial_state(loadout, CH, entry)
    rounds = []
    for pa, oa in moves:
        assert not s.outcome
        rounds.append((s, pa, oa))
        s, _ = resolve_round(s, pa, oa)
    d = LN.staged_debate_steps(CH, picks, debate_start_events(rounds[0][0]), rounds, [None] * len(rounds))
    return rounds[-1][0], s, d["rounds"][-1]["steps"]


def args_of(steps, key):
    return [dict(st.args) for st in steps if st.sys == key]


def test_clash_before_a_break_shows_his_credibility_at_the_clash():
    before, after, steps = last_round(BREAK_AFTER_CLASH)
    assert after.opp_hp == 1.0                       # the break locked him at 1 at the end of the round
    [a] = args_of(steps, "SYS_D01_CLASH")
    assert (a["dmg_p"], a["hp_o"], a["dmg_o"], a["hp_p"]) == ("34", "71", "20", "57")


def test_slip_before_a_stall_cost_shows_her_credibility_at_the_slip():
    before, after, steps = last_round(COST_AFTER_SLIP)
    assert LN._whole(after.player_hp) == "19"        # the repeated stall cost 3 after his fact landed
    [a] = args_of(steps, "SYS_D01_SLIP_NODMG")
    assert a["hp_p"] == "22"


def test_gauges_follow_the_records():
    s, _, _ = last_round(BREAK_AFTER_CLASH)
    pa, oa = BREAK_AFTER_CLASH[2][-1]
    s2, ev = resolve_round(s, pa, oa)
    recs = LN.records(ev, s)
    ks = [r["k"] for r in recs]
    at_odmg = LN.gauges_at(recs, ks.index("oDmg"), s, s2)
    at_ronpa = LN.gauges_at(recs, ks.index("ronpa"), s, s2)
    assert LN._whole(at_odmg[1]) == "71" and at_ronpa[1] == 1.0
    assert LN.gauges_at(recs, ks.index("round"), s, s2) == (s.player_hp, s.opp_hp)    # nothing played yet
