"""Staged debate (00_core_rules.md §16, rules 0.7.1; data d01s): one test per judging-table row and bullet.

Every scenario is a forced replay from the start of the debate (the policy is bypassed) unless the test is about
the policy itself; a few set a gauge directly on a copy of the state to reach a rare situation.
"""

from copy import deepcopy

import pytest

from sherefox_ref.v2 import known as K
from sherefox_ref.v2.data import load_chapter
from sherefox_ref.v2.legal import legal_moves, legal_moves_with_source
from sherefox_ref.v2.model import (
    OA, PA, RES_HELD, RES_PENDING, RES_WON_LINKS, RES_WON_THESIS, SRC_BLOCKED_NOTED, SRC_BLOCKED_PAST, SRC_NO_CLAIM,
    SRC_NOTED, SRC_TABLE, TH_CHAIN, TH_DOWN, TH_UNSAID, A, IllegalAction, Loadout, OpponentAction, PlayerAction,
    initial_state,
)
from sherefox_ref.v2.policy import available_actions, decide, normal_cards, possible_decisions
from sherefox_ref.v2.resolve import debate_start_events, resolve_round
from sherefox_ref.v2.results import compute
from sherefox_ref.v2.rng import DRAWS

CH = load_chapter("d01s")
NOTES = ("PN1", "PN2", "PN3", "PN4", "OBS01")
FULL = Loadout(("E03", "E04", "E05", "E06", "E07", "E08", "E10", "E11"), ("A01", "A04"), NOTES)
AT, FO, RE, PR, LAST = OA.ATTACK, OA.FORCE, OA.REBUT, OA.PARRY, OA.LAST


def argue(c):
    return PlayerAction(PA.ARGUE, c)


def cut(c):
    return PlayerAction(PA.INTERCEPT, c)


def dis(c, t):
    return PlayerAction(PA.DISMANTLE, c, t)


def stall():
    return PlayerAction(PA.STALL)


def o(kind, card=None):
    return OpponentAction(kind, card)


def start(lo=FULL, entry="won"):
    return initial_state(lo, CH, entry)


def run(moves, lo=FULL, entry="won", s=None):
    """Play the moves; returns (final state, list of event lists)."""
    s = start(lo, entry) if s is None else s
    evs = []
    for pa, oa in moves:
        s, ev = resolve_round(s, pa, oa)
        evs.append(ev)
    return s, evs


def kinds(ev):
    return [e["kind"] for e in ev]


def find(ev, kind):
    return [e for e in ev if e["kind"] == kind]


# ------------------------------------------------------------------ data and start


def test_staged_mode_only_with_acts_data():
    assert load_chapter().acts is None and CH.acts is not None
    s = start()
    assert (s.stage, s.stage_round, s.stage_limit, s.stage_result, s.thesis) == (1, 0, 3, [0, 0], [0, 0, 0])
    assert s.ch.max_rounds == 16  # §16.2: 3N + 10
    assert "E01" in s.known and K.view(s, "01C").available  # host exhibit, never carried
    assert K.view(s, "W1A").available  # a claim without evidence is always the player's
    assert debate_start_events(s) == [{"kind": "stage_open", "stage": 1, "issue": "法", "final": False,
                                       "limit": 3, "thesis": "L2"}]
    with pytest.raises(IllegalAction):
        initial_state(Loadout(("E01",)), CH)  # E01 is not carriable
    with pytest.raises(IllegalAction):
        initial_state(FULL, load_chapter(), "won")  # no entry in the unstaged debate
    assert "L2'" not in s.hand and CH.breakers["L2'"] == {"01A", "06A", "W1A"}


def test_key_left_ignores_the_host_exhibit():
    s, _ = run([(stall(), o(RE))] * 0)
    s.outcome, s.grade, s.end_reason = "win", 4, "test"
    assert "E01" not in compute(s).key_left


# ------------------------------------------------------------------ 16.3 the source of a play


def test_source_table_rows():
    s = start()
    assert K.source_of(s, argue("06A")) == SRC_TABLE  # evidence of this stage
    assert K.source_of(s, argue("01A")) == SRC_TABLE  # the host exhibit E01
    assert K.source_of(s, argue("07B")) == SRC_TABLE  # E07 is on the 法 table: every claim of it is usable
    assert K.source_of(s, argue("W1A")) == SRC_TABLE  # a claim without evidence of this stage
    assert K.source_of(s, argue("11A")) == SRC_NOTED  # a later stage, nothing pending
    assert K.source_of(s, stall()) == SRC_NO_CLAIM
    # the table applies to every use of a claim
    for pa in (cut("11A"), dis("11A", "F1")):
        assert K.source_of(s, pa) == SRC_NOTED
    s2, _ = run([(argue("11A"), o(AT, "F1"))])
    assert K.source_of(s2, argue("08A")) == SRC_BLOCKED_NOTED  # the notebook holds one
    assert K.source_of(s2, cut("08A")) == SRC_BLOCKED_NOTED
    assert K.source_of(s2, argue("06A")) == SRC_TABLE


def test_source_past_stage_and_final():
    s, _ = run([(stall(), o(AT, "F1")), (stall(), o(RE)), (stall(), o(AT, "L2"))])
    assert s.stage == 2
    assert K.source_of(s, argue("06A")) == SRC_BLOCKED_PAST
    assert K.source_of(s, argue("W1A")) == SRC_BLOCKED_PAST
    assert K.source_of(s, dis("01A", "L2")) == SRC_BLOCKED_PAST
    assert K.source_of(s, argue("11A")) == SRC_TABLE
    assert K.source_of(s, argue("08A")) == SRC_NOTED
    s, _ = run([(stall(), o(AT, "F2")), (stall(), o(RE)), (stall(), o(AT, "L1"))], s=s)
    assert s.in_final()
    for c in ("06A", "W1A", "11A", "08A", "01A"):
        assert K.source_of(s, argue(c)) == SRC_TABLE


def test_legal_moves_keep_the_bag_and_report_the_source():
    s = start()
    moves = dict((pa, src) for pa, src in legal_moves_with_source(s))
    assert list(moves) == legal_moves(s)
    assert moves[argue("11A")] == SRC_NOTED and moves[argue("06A")] == SRC_TABLE
    assert moves[stall()] == SRC_NO_CLAIM


# ------------------------------------------------------------------ 16.4 the noted round


def _noted_vs(oa, s=None):
    s0 = start() if s is None else s
    s1, ev = resolve_round(s0, argue("11A"), oa)
    return s0, s1, ev


def test_noted_round_vs_attack_and_force():
    for oa, dmg in ((o(AT, "F1"), 16.0), (o(FO, "F1"), 20.0)):
        s0, s1, ev = _noted_vs(oa)
        assert find(ev, "claim_noted") == [{"kind": "claim_noted", "claim": "11A", "stage": 1, "belongs": 2,
                                            "use": "argue"}]
        assert s1.player_chain == [] and s1.player_combo == 0
        assert [n.card for n in s1.opp_chain] == ["F1"]
        assert s0.player_hp - s1.player_hp == dmg and s1.opp_hp == s0.opp_hp
        assert s1.note == "11A" and s1.stage_noted == ["11A", None, None]
        assert s1.flag_hit_player


def test_noted_round_vs_rebut_nothing_happens():
    s0, s1, ev = _noted_vs(o(RE))
    assert "rebut_void" in kinds(ev)
    assert (s1.player_hp, s1.opp_hp) == (s0.player_hp, s0.opp_hp)
    assert not s1.broken_now() and s1.hachiku == 0
    assert not [e for e in find(ev, "psych_event") if e["event"] == "own_rebut_whiff"]
    assert s1.note == "11A"


def test_noted_round_vs_parry_heals_and_reraises():
    s0 = start()
    s0.opp_hp = 200.0
    s0.knocked = ["L4"]  # a knocked lie to re-raise
    s0.hand.remove("L4")
    _, s1, ev = _noted_vs(o(PR), s0)
    assert s1.opp_hp == 205.0 and s1.player_chain == [] and s1.player_combo == 0
    assert find(ev, "reraise") == [{"kind": "reraise", "card": "L4"}] and "L4" in s1.hand


def test_noted_claim_is_not_said():
    lo = Loadout(("E03", "E04", "E05", "E06", "E07", "E08", "E09", "E10"), ("A01", "A04"), NOTES)
    s0 = start(lo)
    s1, _ = resolve_round(s0, argue("09A"), o(AT, "F1"))  # private, psych, belongs to the final
    assert s1.record == [] and s1.cracks == 0 and s1.privates == 0 and "09A" not in s1.psych_used
    s2, _ = resolve_round(start(), argue("10A"), o(AT, "F1"))
    assert s2.record == []


def test_blocked_rounds_resolve_like_noted_ones():
    s, _ = run([(argue("11A"), o(AT, "F1"))])
    s1, ev = resolve_round(s, argue("08A"), o(RE))
    assert find(ev, "claim_blocked")[0]["reason"] == "notebook_full"
    assert "rebut_void" in kinds(ev) and (s1.player_hp, s1.opp_hp) == (s.player_hp, s.opp_hp)
    assert s1.note == "11A" and s1.stage_noted[0] == "11A"
    s2, ev = resolve_round(s, cut("08A"), o(AT, "L2"))
    assert [n.card for n in s2.opp_chain] == ["F1", "L2"] and s2.player_hp == s.player_hp - 16.0 * 1.25


def test_recall_lands_free_and_counts_toward_two_links():
    # 11A noted in stage 1; stage 1 ends; 11A lands when stage 2 opens
    s, evs = run([(argue("11A"), o(AT, "F1")), (stall(), o(RE)), (cut("06A"), o(AT, "L2"))])
    ev = evs[-1]
    order = kinds(ev)
    assert order.index("stage_end") < order.index("stage_open") < order.index("recall_land")
    assert find(ev, "recall_land") == [{"kind": "recall_land", "claim": "11A", "stage": 2, "soph": False,
                                        "crack": False}]
    assert [(n.claim, n.stage) for n in s.player_chain] == [("11A", 2)]
    assert s.player_combo == 0  # combo unchanged
    assert not [e for e in ev if e["kind"] == "opp_damage" and e["cause"] == "argument"]
    assert s.note is None and s.record[-1].claim == "11A" and s.record[-1].use == "recall"  # said now
    assert s.links_from(2) == 1
    # one more link of stage 2 and the stage is won on two standing links
    s, evs = run([(argue("04A"), o(AT, "F2")), (stall(), o(RE)), (stall(), o(AT, "L1"))], s=s)
    assert s.stage_result[1] == RES_WON_LINKS and s.thesis[1] == TH_CHAIN


def test_recall_cannot_knock_the_thesis_down():
    # 11A breaks L1, but L1 is not on his chain when it is recalled; and the stage is not won by it
    s, _ = run([(argue("11A"), o(AT, "F1")), (stall(), o(RE)), (cut("06A"), o(AT, "L2"))])
    assert s.thesis[1] == TH_UNSAID and s.stage_result[1] == RES_PENDING and s.stage == 2
    assert "L1" in s.hand


def test_recall_psych_effect_does_not_fire():
    # 08B (heart-knot P+5 G+15) noted in stage 1, recalled at the final opening
    moves = [(argue("08B"), o(AT, "F1")), (stall(), o(RE)), (stall(), o(AT, "L2")),
             (stall(), o(AT, "F2")), (stall(), o(RE)), (stall(), o(AT, "L1"))]
    s, evs = run(moves)
    assert s.in_final() and [n.claim for n in s.player_chain] == ["08B"]
    assert not [e for e in evs[-1] if e["kind"] == "psych_event" and e["event"] == "heart_knot"]
    assert "08B" not in s.psych_used


def test_recall_cannot_trigger_a_break():
    # both stages won, he is off guard, a claim recalled at the final opening: no break until she lands one
    moves = [(argue("10A"), o(AT, "F1")), (cut("06A"), o(AT, "L2")),
             (stall(), o(AT, "F2")), (cut("11A"), o(AT, "L1"))]
    s, evs = run(moves)
    assert s.in_final() and s.stages_won == 2 and s.broken_now() and s.links_from(3) == 1
    assert s.endgame is None and "ronpa" not in kinds(evs[-1])
    s1, ev = resolve_round(s, argue("08A"), o(PR))
    assert "ronpa" in kinds(ev)


def test_one_noted_claim_in_the_whole_debate():
    # noted in stage 1 for the final; stage 2 bag picks are blocked until it is recalled
    s, _ = run([(argue("10A"), o(AT, "F1")), (stall(), o(RE)), (stall(), o(AT, "L2"))])
    assert s.stage == 2 and s.note == "10A"
    assert K.source_of(s, argue("08A")) == SRC_BLOCKED_NOTED
    s, _ = run([(stall(), o(AT, "F2")), (stall(), o(RE)), (stall(), o(AT, "L1"))], s=s)
    assert s.note is None and [n.claim for n in s.player_chain] == ["10A"]
    # after a recall a new one could be noted again (only stages before the final can note)
    s2, _ = run([(argue("11A"), o(AT, "F1")), (stall(), o(RE)), (cut("06A"), o(AT, "L2"))])
    assert s2.note is None and K.source_of(s2, argue("08A")) == SRC_NOTED


# ------------------------------------------------------------------ 16.5 his play inside a stage


def test_stage_card_availability():
    s = start()
    assert normal_cards(s) == ["F1", "L2"]
    with pytest.raises(IllegalAction):
        resolve_round(s, stall(), o(AT, "L1"))
    with pytest.raises(IllegalAction):
        resolve_round(s, stall(), o(AT, "F2"))
    s, _ = run([(stall(), o(AT, "F1")), (stall(), o(RE)), (cut("06A"), o(AT, "L2"))])
    assert s.stage == 2 and "L2'" in s.hand
    assert normal_cards(s) == ["F2", "L1"]  # L2' only in the final stage
    with pytest.raises(IllegalAction):
        resolve_round(s, stall(), o(AT, "L2'"))
    assert [c for c in s.ch.unfav_order if c in s.hand] == ["U1", "U2"]
    s, _ = run([(stall(), o(AT, "F2")), (stall(), o(RE)), (cut("11A"), o(AT, "L1"))], s=s)
    assert s.in_final() and "L2'" in normal_cards(s) and "L1'" in normal_cards(s)


def test_first_speech_fact_then_thesis():
    s = start()
    speaking = {(k, c) for k, c, _ in possible_decisions(s) if k in (AT, FO)}
    assert {c for _, c in speaking} == {"F1"}
    s, _ = run([(stall(), o(AT, "F1"))])
    assert {c for k, c, _ in possible_decisions(s) if k in (AT, FO)} == {"L2"}


def test_forced_thesis_on_the_last_round():
    s, _ = run([(stall(), o(AT, "F1")), (stall(), o(RE))])
    assert s.stage_round + 1 == s.stage_limit == 3
    ds = possible_decisions(s)
    assert {(k, c) for k, c, _ in ds} <= {(AT, "L2"), (FO, "L2")}
    assert (AT, "L2") in {(k, c) for k, c, _ in ds}
    # a forced 立論 shows in the tell (the tell is built after the override)
    for k, c, t in ds:
        assert c == "L2" and t[3] == "L2"
    # entry lost: the first stage has 2 rounds, so round 2 is the last one
    s2, _ = run([(stall(), o(AT, "F1"))], entry="lost")
    assert {c for _, c, _ in possible_decisions(s2)} == {"L2"}


def test_forced_thesis_decision_label():
    from sherefox_ref.v2.policy import _EnumChooser
    s, _ = run([(stall(), o(PR)), (stall(), o(RE))])
    seen, stack = set(), [[]]
    while stack:
        path = stack.pop()
        c = _EnumChooser(path)
        d = decide(s, c)
        seen.add((d.action.kind, d.forced))
        assert d.action.card == "L2"
        for depth in range(len(path), len(c.branching)):
            for k in range(1, c.branching[depth]):
                stack.append(c.taken[:depth] + [k])
    assert (AT, "thesis") in seen and all(f == "thesis" for k, f in seen if k == AT and f is not None)


def test_no_playable_card_he_cannot_speak():
    s, _ = run([(stall(), o(AT, "F1")), (stall(), o(AT, "L2"))])
    assert normal_cards(s) == [] and s.stage_round == 2
    assert available_actions(s) == [RE, PR]
    assert OA.ATTACK not in available_actions(s) and OA.FORCE not in available_actions(s)
    # angry and no playable card: 反駁 or 周旋 by the base weights (not the 怒氣 split, not a fixed 周旋)
    s2 = deepcopy(s)
    s2.psych[A] = 90.0
    s2.over[A] = True
    assert available_actions(s2) == [RE, PR]

    class Rec:
        def __init__(self):
            self.calls = []

        def weighted(self, items, draw):
            self.calls.append((draw, list(items)))
            return items[0][0]

        def percent(self, p, draw):
            self.calls.append((draw, p))
            return False

        def uniform(self, xs, draw):
            self.calls.append((draw, list(xs)))
            return xs[0]

    r = Rec()
    d = decide(s2, r)
    assert d.forced == "rage" and d.action.kind == RE
    assert ("base", [(RE, 35), (PR, 20)]) in r.calls


def test_draw_contract_unchanged_in_staged_mode():
    """Every draw is one of the contract's five, each at most once per decision, in contract order."""
    from sherefox_ref.v2.play import play

    class Rec:
        def __init__(self, inner):
            self.inner, self.names = inner, []

        def weighted(self, items, draw):
            self.names.append(draw)
            return self.inner.weighted(items, draw)

        def percent(self, p, draw):
            self.names.append(draw)
            return self.inner.percent(p, draw)

        def uniform(self, xs, draw):
            self.names.append(draw)
            return self.inner.uniform(xs, draw)

    from sherefox_ref.v2.policy import RngChooser
    from sherefox_ref.v2.rng import DebateRng
    for seed in range(20):
        states = []
        play(FULL, seed, data="d01s", states=states)
        for s in states:
            if s.outcome:
                continue
            r = Rec(RngChooser(DebateRng(seed)))
            decide(s, r)
            assert len(r.names) == len(set(r.names))
            assert r.names == sorted(r.names, key=DRAWS.index)


def test_not_after_claims_removes_f3():
    # stage 1 lost (F3 kept), then 07A stands on her chain: F3 leaves his hand at once
    s, evs = run([(stall(), o(RE)), (stall(), o(RE)), (argue("07A"), o(AT, "L2"))])
    assert s.stage_result[0] == RES_HELD
    assert "F3" not in s.hand
    assert {"kind": "card_dropped", "card": "F3", "reason": "not_after", "claim": "07A"} in evs[-1]
    s2, _ = run([(stall(), o(RE)), (stall(), o(RE)), (stall(), o(AT, "L2"))])
    assert "F3" in s2.hand and "L3" in s2.hand


def test_dropped_if_stage_won_either_way():
    s, ev = run([(stall(), o(AT, "F1")), (cut("06A"), o(AT, "L2"))])
    assert "F3" not in s.hand and "L3" not in s.hand
    s, _ = run([(argue("06A"), o(AT, "F1")), (argue("01C"), o(PR)), (stall(), o(AT, "L2"))])
    assert s.stage_result[0] == RES_WON_LINKS and "F3" not in s.hand and "L3" not in s.hand


def test_final_thesis_void_and_its_retraction_card():
    moves = [(stall(), o(AT, "F1")), (cut("06A"), o(AT, "L2")),
             (stall(), o(AT, "F2")), (cut("11A"), o(AT, "L1")),
             (cut("10A"), o(AT, "L5"))]
    s, evs = run(moves)
    assert "L5" not in s.knocked and "L5" not in s.hand and s.thesis[2] == TH_DOWN
    assert "L5'" in s.hand and "L5'" in normal_cards(s)
    assert kinds(evs[-1]).index("thesis_void") < kinds(evs[-1]).index("retract_card")
    # a parry cannot re-raise it
    s1, ev = resolve_round(s, stall(), o(PR))
    assert "L5" not in s1.hand and not find(ev, "reraise")
    # L5' is playable at once and has its own breakers (10B no longer works)
    s2, ev = resolve_round(s, cut("10B"), o(AT, "L5'"))
    assert not find(ev, "claim_cut")
    s3, ev = resolve_round(s, cut("08A"), o(AT, "L5'"))
    assert find(ev, "claim_cut") and "L5'" in s3.knocked  # a retraction card is a normal lie


# ------------------------------------------------------------------ 16.6 stage end


def test_stage_end_row_debate_over():
    s = start()
    s.player_hp = 10.0
    s1, ev = resolve_round(s, stall(), o(FO, "F1"))
    assert s1.outcome == "loss" and s1.stage_result == [RES_PENDING, RES_PENDING]
    assert "stage_end" not in kinds(ev)


def test_stage_end_row_thesis_down_by_cut_ends_at_once():
    s, ev = run([(cut("06A"), o(AT, "F1"))])  # wrong card: F1 is a fact
    assert s.stage == 1
    s, evs = run([(stall(), o(AT, "F1")), (cut("06A"), o(AT, "L2"))])
    e = find(evs[-1], "stage_end")[0]
    assert e == {"kind": "stage_end", "stage": 1, "issue": "法", "result": "won_thesis", "won": True,
                 "thesis_broken": True, "links": 0, "stages_won": 1}
    assert s.stage == 2 and s.stage_round == 0 and s.stage_limit == 3
    assert "L2" not in s.hand and "L2" not in s.knocked and "L2'" in s.hand  # void


def test_stage_end_row_thesis_down_by_dismantle_with_same_round_reraise():
    # L2 lands, then is dismantled while he parries: the parry re-raises it, still a win (§16.6 row 2)
    s, evs = run([(stall(), o(AT, "F1")), (argue("W1A"), o(AT, "L2")), (dis("06A", "L2"), o(PR))])
    assert find(evs[-1], "reraise") and find(evs[-1], "stage_end")[0]["result"] == "won_thesis"
    assert "L2" not in s.hand and "L2" not in s.reraised and "L2" not in s.knocked


def test_stage_end_row_limit_two_links_or_held():
    s, evs = run([(argue("06A"), o(AT, "F1")), (argue("W1A"), o(RE)), (argue("01C"), o(AT, "L2"))])
    assert find(evs[-1], "stage_end")[0]["result"] == "won_links"
    assert s.stage_result[0] == RES_WON_LINKS and s.thesis[0] == TH_CHAIN and "L2" in [n.card for n in s.opp_chain]
    s, evs = run([(argue("06A"), o(AT, "F1")), (stall(), o(RE)), (stall(), o(AT, "L2"))])
    assert find(evs[-1], "stage_end")[0]["result"] == "held" and s.stages_won == 0
    assert "L2'" not in s.hand  # no retraction card unless the thesis fell


def test_stage_end_row_continue():
    s, evs = run([(argue("06A"), o(AT, "F1")), (argue("W1A"), o(PR))])
    assert s.stage == 1 and s.stage_round == 2 and not find(evs[-1], "stage_end")


def test_zero_inside_a_stage_with_last_card_and_late_judging():
    # he picked up E07 (P07): the last card keeps the debate going. The round that zeroes him does not count
    # as a stage round; the endgame round does; the thesis that fell in the zero round is judged after it.
    lo = Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E11"), ("A01", "A02"), NOTES)
    s, _ = run([(stall(), o(AT, "F1"))], lo=lo)
    s.opp_hp = 15.0
    s1, ev = resolve_round(s, cut("06A"), o(AT, "L2"))
    assert s1.endgame is not None and s1.stage == 1 and s1.stage_round == 1 and s1.pend_down
    assert "stage_end" not in kinds(ev)
    s2, ev = resolve_round(s1, PlayerAction(PA.ACCEPT), o(LAST, "P07"))
    assert s2.outcome is None and find(ev, "stage_end")[0]["result"] == "won_thesis"
    assert s2.stage == 2 and s2.stages_won == 1 and not s2.pend_down


def test_zero_inside_a_stage_counts_the_endgame_round():
    lo = Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E11"), ("A01", "A02"), NOTES)
    s, _ = run([(stall(), o(AT, "F1"))], lo=lo)
    s.opp_hp = 5.0
    s1, _ = resolve_round(s, argue("W1A"), o(PR))  # zero, P07 next
    assert s1.endgame and s1.stage_round == 1
    s2, _ = resolve_round(s1, PlayerAction(PA.ACCEPT), o(LAST, "P07"))
    assert s2.stage == 1 and s2.stage_round == 2
    s3, ev = resolve_round(s2, argue("06A"), o(AT, "L2"))
    assert find(ev, "stage_end")[0]["result"] == "won_links"


# ------------------------------------------------------------------ 16.7 break, reverse break, keystone


def _final_with(won):
    """Reach the final stage having won `won` stages (by knocking the thesis down)."""
    m1 = [(stall(), o(AT, "F1")), (cut("06A"), o(AT, "L2"))] if won >= 1 else \
        [(stall(), o(AT, "F1")), (stall(), o(RE)), (stall(), o(AT, "L2"))]
    m2 = [(stall(), o(AT, "F2")), (cut("11A"), o(AT, "L1"))] if won >= 2 else \
        [(stall(), o(AT, "F2")), (stall(), o(RE)), (stall(), o(AT, "L1"))]
    s, _ = run(m1 + m2)
    assert s.in_final() and s.stages_won == won
    return s


def test_no_break_before_the_final_stage():
    s, _ = run([(stall(), o(RE))])
    assert s.broken_now()
    s.player_chain = []
    s1, ev = resolve_round(s, argue("06A"), o(PR))
    assert "ronpa" not in kinds(ev)


def test_break_with_all_stages_won_needs_one_link():
    s = _final_with(2)
    assert s.broken_now()  # the cut of L1
    s1, ev = resolve_round(s, argue("08A"), o(PR))
    assert "ronpa" in kinds(ev) and s1.links_from(3) == 1


def test_break_with_one_stage_won_needs_three_final_links():
    s = _final_with(1)
    s, ev = resolve_round(s, argue("08A"), o(PR))
    s, ev = resolve_round(s, argue("10A"), o(RE))  # blocked? 10A proper, no refuting line -> blocked
    s, ev = resolve_round(s, argue("10A"), o(PR))
    s, ev = resolve_round(s, stall(), o(RE))  # he whiffs: off guard
    assert s.broken_now() and s.links_from(3) == 2
    s1, ev = resolve_round(s, argue("04A"), o(PR))  # third final link, issues need not differ
    assert "ronpa" in kinds(ev)
    s2 = deepcopy(s)
    s2.player_chain = s2.player_chain[:-1]  # only one final link before it: two after landing
    s2b, ev = resolve_round(s2, argue("04A"), o(PR))
    assert "ronpa" not in kinds(ev)


def test_no_break_with_no_stage_won_and_grade_capped():
    s = _final_with(0)
    s.broken_until = s.round
    s.player_chain = []
    for c in ("08A", "10A", "04A", "04B"):
        s, ev = resolve_round(s, argue(c), o(PR))
        assert "ronpa" not in kinds(ev)
    s.opp_hp = 5.0
    s.broken_until = 0
    s, ev = resolve_round(s, argue("05A"), o(PR))
    assert s.endgame and s.endgame["trigger"] == "zero"
    s, ev = resolve_round(s, PlayerAction(PA.CUT, "04B"), o(LAST, "K1"))
    assert s.outcome == "win" and s.grade == 4
    # a guilt confession in the final stage with no stage won is capped at 4 too
    s = _final_with(0)
    s.psych[1] = 99.0
    s.player_chain = []
    s, ev = resolve_round(s, argue("08B"), o(PR))
    assert s.end_reason == "confession" and s.grade == 4


def test_reverse_break_only_in_the_final_stage():
    from sherefox_ref.v2.model import ONode
    chain = [ONode("L3", "動"), ONode("F2", "機"), ONode("L4", "機")]  # a long chain of his, set by hand
    s = start()
    s.shisshu = True
    s.opp_chain = list(chain)
    s1, ev = resolve_round(s, stall(), o(AT, "F1"))
    assert "reverse_ronpa" not in kinds(ev) and len(s1.opp_chain) == 4
    s = _final_with(1)
    s.shisshu = True
    s.opp_chain = list(chain)
    s1, ev = resolve_round(s, stall(), o(AT, "L5"))
    assert "reverse_ronpa" in kinds(ev) and s1.player_locked


def test_keystone_dismantle_break_needs_b_and_c():
    base = [(stall(), o(AT, "F1")), (argue("W1A"), o(AT, "L2")), (stall(), o(RE)),  # stage 1 held, L2 on chain
            (stall(), o(AT, "F2")), (cut("11A"), o(AT, "L1"))]  # stage 2 won by the cut: off guard
    s, _ = run(base)
    assert s.stages_won == 1 and s.broken_now() and s.stage_result[0] == RES_HELD
    s1, ev = resolve_round(s, dis("06A", "L2"), o(PR))
    assert find(ev, "keystone_break")[0] == {"kind": "keystone_break", "claim": "06A", "card": "L2",
                                            "via": "dismantle"}
    assert find(ev, "ronpa")[0]["via"] == "keystone" and s1.endgame
    # (c) fails: not off guard and above 50%: only removed
    s2 = deepcopy(s)
    s2.broken_until = 0
    s2b, ev = resolve_round(s2, dis("06A", "L2"), o(PR))
    assert not find(ev, "keystone_break") and "ronpa" not in kinds(ev) and "L2" not in [n.card for n in s2b.opp_chain]
    # (c) by credibility
    s3 = deepcopy(s2)
    s3.opp_hp = 100.0
    s3b, ev = resolve_round(s3, dis("06A", "L2"), o(PR))
    assert find(ev, "keystone_break")
    # (b) fails: no stage won
    s4, _ = run([(stall(), o(AT, "F1")), (argue("W1A"), o(AT, "L2")), (stall(), o(RE)),
                 (stall(), o(AT, "F2")), (stall(), o(RE)), (stall(), o(AT, "L1"))])
    s4.broken_until = s4.round
    s4b, ev = resolve_round(s4, dis("06A", "L2"), o(PR))
    assert s4.stages_won == 0 and not find(ev, "keystone_break") and "ronpa" not in kinds(ev)


def test_keystone_cut_only_in_the_final_with_b_and_c():
    # stage 1: cutting L2 while he is off guard is a thesis knock-down, not a break
    s, _ = run([(stall(), o(RE))])
    assert s.broken_now()
    s1, ev = resolve_round(s, cut("06A"), o(AT, "F1"))
    s1, ev = resolve_round(s1, cut("06A"), o(AT, "L2"))
    assert "ronpa" not in kinds(ev) and find(ev, "stage_end")
    # final: L2 back in his hand by a re-raise, stage 2 won, he is off guard -> cutting it breaks him
    s = _final_with(1)
    s.hand.append("L2")
    s.broken_until = s.round
    s1, ev = resolve_round(s, cut("06A"), o(AT, "L2"))
    assert find(ev, "keystone_break")[0]["via"] == "cut" and "ronpa" in kinds(ev)


# ------------------------------------------------------------------ 16.8 time limit


def _at_last_round():
    s = _final_with(2)
    s.round = 16
    s.broken_until = 16
    return s


@pytest.mark.parametrize("mine,his,outcome,ahead", [(70.0, 100.0, "win", "player"),
                                                    (49.0, 100.0, "loss", "opponent"),
                                                    (70.0, 115.0, "loss", "level")])
def test_time_limit(mine, his, outcome, ahead):
    s = _at_last_round()
    s.broken_until = 0
    s.player_hp, s.opp_hp = mine, his
    s1, ev = resolve_round(s, argue("05A"), o(RE))  # blocked by his rebuttal: nothing changes
    e = find(ev, "round_limit")[0]
    assert e["ahead"] == ahead and s1.outcome == outcome and s1.end_reason == "round_limit"
    assert (s1.grade == 4) == (outcome == "win")


def test_time_limit_does_not_interrupt_the_endgame():
    s = _at_last_round()
    s1, ev = resolve_round(s, argue("08A"), o(PR))  # break on round 16
    assert s1.endgame is not None and s1.outcome is None and not find(ev, "round_limit")
    s2, ev = resolve_round(s1, PlayerAction(PA.CUT, "04B"), o(LAST, "K1"))
    assert s2.outcome == "win" and s2.grade == 1 and s2.round == 18
    # the endgame that leaves the debate going is followed by the time limit
    lo = Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E11"), ("A01", "A02"), NOTES)
    s, _ = run([(stall(), o(AT, "F1")), (cut("06A"), o(AT, "L2")), (stall(), o(AT, "F2")),
                (cut("11A"), o(AT, "L1"))], lo=lo)
    s.round = 16
    s.broken_until = 16
    s1, ev = resolve_round(s, argue("08A"), o(PR))
    assert s1.endgame["card"] == "P07"
    s2, ev = resolve_round(s1, PlayerAction(PA.ACCEPT), o(LAST, "P07"))
    assert find(ev, "round_limit") and s2.outcome is not None


# ------------------------------------------------------------------ events and stage names


def test_land_cut_dismantle_events():
    s, evs = run([(argue("06A"), o(AT, "F1"))])
    assert find(evs[0], "claim_land") == [{"kind": "claim_land", "claim": "06A", "stage": 1}]
    s, evs = run([(stall(), o(AT, "F1")), (cut("01A"), o(AT, "L2"))])
    assert find(evs[-1], "claim_cut") == [{"kind": "claim_cut", "claim": "01A", "card": "L2", "stage": 1}]
    s, evs = run([(stall(), o(AT, "F1")), (argue("W1A"), o(AT, "L2")), (dis("06A", "L2"), o(RE))])
    assert find(evs[-1], "claim_dismantle") == [{"kind": "claim_dismantle", "claim": "06A", "card": "L2",
                                                 "stage": 1}]


# ------------------------------------------------------------------ cases the designers' traces do not cover


def test_card_played_in_the_round_its_blocking_claim_lands():
    # 07A lands in the same round he plays F3 (final stage, stage 1 held): F3 is played, nothing to remove
    s = _final_with(0)
    assert "F3" in s.hand
    s.hand.remove("F3")
    s.hand.insert(0, "F3")
    s1, ev = resolve_round(s, argue("07A"), o(AT, "F3"))
    assert "F3" in [n.card for n in s1.opp_chain] and not find(ev, "card_dropped")


def test_sophistry_in_a_stage_and_exposed_off_balance():
    s = start()
    assert K.view(s, "01B").soph  # A01 known
    s1, ev = resolve_round(s, argue("01B"), o(AT, "F1"))
    assert s1.player_chain[0].cracked and s1.cracks == 1 and s1.links_from(1) == 1
    s2, ev = resolve_round(s, argue("01B"), o(RE))
    assert find(ev, "exposed") and s2.shisshu  # 失守 works inside a stage
    s3, ev = resolve_round(s2, stall(), o(AT, "F1"))
    assert s2.player_hp - s3.player_hp == pytest.approx(16.0 * 0.5 * 1.25)


def test_recall_of_a_sophistry_carries_its_crack():
    lo = Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E11"), ("A01", "A02"), NOTES)
    s, evs = run([(argue("02B"), o(AT, "F1")), (stall(), o(RE)), (stall(), o(AT, "L2"))], lo=lo)
    r = find(evs[-1], "recall_land")[0]
    assert r == {"kind": "recall_land", "claim": "02B", "stage": 2, "soph": True, "crack": True}
    assert s.cracks == 1 and s.player_chain[-1].cracked and s.record[-1].crack


def test_recall_with_a_red_crack():
    # 07A said in stage 1; 04C (stage 2, exclusive with 07A) noted, recalled: −10 and 07A leaves her chain
    s, evs = run([(argue("07A"), o(AT, "F1")), (argue("04C"), o(RE)), (stall(), o(AT, "L2"))])
    ev = evs[-1]
    assert find(ev, "red_crack")[0]["removed"] == ["07A"]
    assert [n.claim for n in s.player_chain] == ["04C"] and s.cracks == 1
    assert [e for e in ev if e["kind"] == "player_damage" and e["cause"] == "contradiction"][0]["amount"] == 10.0


def test_catching_his_words_is_on_the_table():
    s, _ = run([(stall(), o(AT, "F1")), (cut("06A"), o(AT, "L2")), (stall(), o(AT, "U1"))])
    assert s.stage == 2 and s.catch_card == "U1"
    pa = PlayerAction(PA.ARGUE, "CATCH")
    assert K.source_of(s, pa) == SRC_TABLE
    s1, ev = resolve_round(s, pa, o(PR))
    assert find(ev, "claim_land")[0]["claim"] == "CATCH:U1" and s1.links_from(2) == 1


def test_psych_card_from_the_bag_is_noted():
    lo = Loadout(("E02", "E03", "E04", "E06", "E08", "E09", "E10", "P1"), ("A02",), NOTES)
    s = start(lo)
    assert K.source_of(s, argue("P1A")) == SRC_NOTED
    s1, ev = resolve_round(s, argue("P1A"), o(AT, "F1"))
    assert s1.psych_card_uses == 0 and s1.note == "P1A"


def test_cover_on_a_noted_round_is_spent_without_effect():
    s0 = start()
    pa = PlayerAction(PA.ARGUE, "11A", guard=True)
    s1, ev = resolve_round(s0, pa, o(FO, "F1"))
    assert s1.guard_used and not find(ev, "guard_saved") and s1.player_hp == s0.player_hp - 20.0


def test_his_pickups_are_stage_cards():
    # E06 and E07 left behind: P06 (法, fav) is playable in stage 1; P07 is kept as his last card
    lo = Loadout(("E02", "E03", "E04", "E05", "E08", "E10", "E11", "E12"), ("A01", "A02"), NOTES)
    s = start(lo)
    assert s.reserved_last == "P07" and "P06" in s.hand
    assert normal_cards(s) == ["F1", "L2", "P06"]
    s1, _ = resolve_round(s, stall(), o(AT, "P06"))
    assert "P06" in [n.card for n in s1.opp_chain]
