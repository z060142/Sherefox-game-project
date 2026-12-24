"""The drama tables and the selection rules (sherefox_ref.v2.drama; docs/debate-drama-v2.md): the loader fails on
anything outside the fixed vocabulary, the condition grammar, the DNF the flow evaluates, and the selection rules
one by one on hand-made states."""

import itertools
import random
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest

from sherefox_ref.v2 import drama as D
from sherefox_ref.v2.data import load_chapter

CH = load_chapter("d01s")
DR = D.load()


# ------------------------------------------------------------------------------------------------ loader


def test_tables_load_and_every_index_scene_has_rows():
    assert len(DR.index) == 54
    assert DR.unindexed == ("search_permit",)          # bridge_scenes.csv: before the investigation, not a debate scene
    for r in DR.index:
        ns = [x.line for x in DR.rows[r.scene]]
        assert ns[0] >= 1 and ns == sorted(set(ns))
    # design 0bbc7af (16.14): the three title cards (line 1) were deleted; the other lines keep their numbers
    for sc in ("method_open", "act1_open", "final_open"):
        assert DR.rows[sc][0].line == 2
    assert not [x for rs in DR.rows.values() for x in rs if x.fx == "card"]


def test_copies_are_the_design_commit():
    readme = (D.DRAMA_DIR / "README.md").read_text(encoding="utf-8")
    assert "0bbc7af" in readme


def _broken(edit):
    """Build the tables from a temporary copy of the data with one file edited; the copy is deleted."""
    with tempfile.TemporaryDirectory(prefix="sherefox-drama-") as tmp:
        d = Path(tmp) / "d"
        shutil.copytree(D.DRAMA_DIR, d)
        name, old, new = edit
        p = d / name
        text = p.read_text(encoding="utf-8")
        assert old in text
        p.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")
        D.build(d, CH, frozenset(D.package_strings()))


@pytest.mark.parametrize("edit", [
    ("scene_index.csv", "method_land_W1A,scene,method_scenes.csv,any,claim_land,", "method_land_W1A,scene,method_scenes.csv,any,claim_landed,"),
    ("scene_index.csv", ",,,reason=1,,0", ",,,reason_is=1,,0"),
    ("scene_index.csv", "stage_won&stage_claim_broken", "stage_won&&stage_claim_broken"),
    ("scene_index.csv", "opp_hp<=50%", "opp_hp<=50"),
    ("scene_index.csv", "!played:final_09A", "!played:final_99A"),
    ("scene_index.csv", "flag:excuse_candle", "flag:excuse_cake"),
    ("scene_index.csv", "scene:method_open,1", "act:method_open,1"),
    ("scene_index.csv", "do:break", "do:dance"),
    ("scene_index.csv", "scene:recall,1", "scene:recal,1"),
    ("scene_index.csv", "method_land_W1A,scene,method_scenes.csv,any", "method_land_W1A,scene,method_scenes.csv,手"),
    ("scene_index.csv", "method_land_W1A,scene,", "method_land_W1A,beat,"),
    ("scene_index.csv", ",claim_cut,06A,L2,", ",claim_cut,06Z,L2,"),
    ("scene_index.csv", ",claim_cut,06A,L2,", ",claim_cut,06A,L9,"),
    ("scene_index.csv", "method_land_W1A,scene,method_scenes.csv", "method_land_W1B,scene,method_scenes.csv"),
    ("scene_index.csv", "method_land_W1A,scene,method_scenes.csv", "method_land_W1A,scene,act1_scenes.csv"),
    ("scene_line_swaps.csv", "act1_land_11,1,", "act1_land_11,9,"),
    ("scene_line_swaps.csv", "CLM_D01_11B_LINE", "CLM_D01_11Z_LINE"),
    ("scene_line_conditions.csv", "method_win,1,", "method_win,12,"),
    ("scene_line_conditions.csv", "method_win,1,stage_claim_broken", "method_win,1,stage_claim_down"),
    ("method_scenes.csv", ",CLM_D01_05A_LINE,", ",CLM_D01_05Z_LINE,"),
    ("method_scenes.csv", "method_open,,3,巴斯克維爾", "method_open,,3,巴斯克"),
    # 16.14: no title card; lines must rise (a gap is allowed: a deleted row keeps the others' numbers)
    ("method_scenes.csv", ",,Sherefox,,塞德里克,鎮定,spot_r,,", ",,Sherefox,,塞德里克,鎮定,spot_r,card,"),
    ("method_scenes.csv", "method_open,,3,", "method_open,,2,"),
    # stage_last_round: a scene of that event alone, no context terms
    ("scene_index.csv", "method_press,scene,method_scenes.csv,法,stage_last_round,,,",
     "method_press,scene,method_scenes.csv,法,stage_last_round,,,opp_off_guard"),
    ("scene_index.csv", "method_press,scene,method_scenes.csv,法,stage_last_round,",
     "method_press,scene,method_scenes.csv,法,stage_last_round|stage_open,"),
    ("method_scenes.csv", "method_open,,6,巴斯克維爾,犯人不要插嘴！,,Sherefox,巴斯克維爾,塞德里克,鎮定,,shake,",
     "method_open,,6,巴斯克維爾,犯人不要插嘴！,,Sherefox,巴斯克維爾,塞德里克,鎮定,,boom,"),
    ("method_scenes.csv", "method_open,,3,", "method_open,,4,"),
    ("scenes_en.csv", "entry_open,1,", "entry_open,9,"),
])
def test_loader_fails_loudly(edit):
    with pytest.raises(D.DramaDataError):
        _broken(edit)


# ------------------------------------------------------------------------------------------------ grammar


def st(**kw):
    s = D.new_state(DR)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def ctx(**kw):
    return D.Ctx(kw.pop("event", "claim_land"), opp_max=230.0, **kw)


def test_negation_covers_the_whole_comparison():
    c = D.parse_cond("stages_won>=1&!stages_won>=2")
    assert [D.holds(c, st(stages_won=n), ctx(), DR) for n in (0, 1, 2)] == [False, True, False]


def test_and_binds_tighter_than_or_and_parentheses():
    a = D.parse_cond("opp_off_guard|stages_won>=1&topic_closed")
    b = D.parse_cond("(opp_off_guard|stages_won>=1)&topic_closed")
    s = st(stages_won=0)
    assert D.holds(a, s, ctx(off_guard=True), DR) and not D.holds(b, s, ctx(off_guard=True), DR)


def test_dnf_of_the_keystone_scene():
    r = DR.by_name["act3_dismantle_L2"]
    assert [[t.text for t, _ in cl] for cl in r.requires.dnf] == [["stages_won>=1", "opp_hp<=50%"],
                                                                 ["stages_won>=1", "opp_off_guard"]]


@pytest.mark.parametrize("bad", ["foo", "stages_won>>1", "stages_won>=x", "opp_hp<=50", "reason=1%", "flag:nope",
                                 "played:nope", "entry_won&", "(entry_won", "entry_won)", "!", "a b",
                                 "player_pct>his_pct", "stage_won!=1"])
def test_grammar_errors(bad):
    with pytest.raises(D.DramaDataError):
        D.parse_cond(bad, {r.scene: r.no for r in DR.index})


def test_flag_set_this_round_refers_to_the_flag_named():
    c = DR.by_name["act1_03A_callback"].requires
    t = next(t for cl in c.dnf for t, _ in cl if t.code == D.T_FLAG_SET_THIS_ROUND)
    assert t.arg == D.FLAG_INDEX["excuse_candle"]
    assert D.holds(c, st(flags=[3, 0, 0], round=5), ctx(), DR)
    assert not D.holds(c, st(flags=[5, 0, 0], round=5), ctx(), DR)


def test_dnf_equals_the_tree_for_every_condition_of_the_data():
    conds = [r.requires for r in DR.index] + [x.cond for rs in DR.rows.values() for x in rs]
    rnd = random.Random(1)
    for _ in range(400):
        s = st(stage=rnd.randint(0, 3), reason=rnd.randint(0, 3), entry=rnd.randint(0, 2),
               stages_won=rnd.randint(0, 2), note=rnd.choice([0, 1 + DR.claims.index("11A")]),
               round=rnd.randint(1, 4), played=[rnd.randint(0, 1) for _ in DR.index],
               flags=[rnd.choice([0, 1, 2, 3, 4]) for _ in D.FLAGS])
        c = ctx(stage_won=rnd.random() < .5, thesis_broken=rnd.random() < .5, topic_closed=rnd.random() < .5,
                opp_hp=rnd.uniform(0, 230), off_guard=rnd.random() < .5, player_pct=rnd.random(),
                opp_pct=rnd.random())
        for cond in conds:
            assert D.holds(cond, s, c, DR) == D.holds_tree(cond.ast, s, c, DR), cond.text


# ------------------------------------------------------------------------------------------------ selection


def names(plays):
    return [p.scene for p in plays if p.kind == "scene"]


def test_first_match_in_index_order_and_once():
    s = st(stage=3, round=4)
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="10A", card="L5"))) == ["final_cut_10A_slip"]
    s = st(stage=3, round=4)
    s.played[DR.by_name["final_09A"].no] = 1
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="10A", card="L5"))) == ["final_cut_10A"]
    assert s.played[DR.by_name["final_cut_10A"].no] == 1
    s.round = 7
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="10A", card="L5"))) == []


def test_stage_filter():
    s = st(stage=3, round=9)
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="06A", card="L2"))) == []   # method_cut_*: 法 only
    s = st(stage=1, round=1)
    assert names(D.play_event(DR, s, ctx(event="stage_open"))) == ["method_open"]


def test_earlier_stage_scenes_can_play_in_the_final_stage():
    """9d3db8f: the land scenes of stages 1 and 2 and act1_cut_* have stage any; once and one per round unchanged."""
    s = st(stage=3, round=9)
    assert names(D.play_event(DR, s, ctx(claim="04A"))) == ["act1_04A"]
    assert names(D.play_event(DR, s, ctx(claim="W1A"))) == []                  # one per round
    s.round = 10
    assert names(D.play_event(DR, s, ctx(claim="W1A"))) == ["method_land_W1A"]
    s.round = 11
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="11B", card="L1"))) == ["act1_cut_11"]
    s.round = 12
    assert names(D.play_event(DR, s, ctx(claim="04A"))) == []                  # once


def test_land_11_not_after_he_admitted_leaving_his_seat():
    for cut in ("act1_cut_11", "act1_cut_03A", "act1_cut_12A"):
        s = st(stage=3, round=9)
        s.played[DR.by_name[cut].no] = 1
        assert names(D.play_event(DR, s, ctx(claim="11A"))) == []
    s = st(stage=3, round=9)
    assert names(D.play_event(DR, s, ctx(claim="11A"))) == ["act1_land_11"]


def test_keystone_scene_on_a_cut_too():
    s = st(stage=3, round=8, stages_won=1)
    plays = D.play_event(DR, s, ctx(event="claim_cut", claim="01A", card="L2", off_guard=True), broke=True)
    assert names(plays) == ["act3_dismantle_L2"] and plays[-1] == D.Play("do", key="break", ok=True)


def test_switch_off_leaves_out_claim_level_scenes_only():
    s = st(stage=2, round=5, flags=[2, 0, 0])
    assert D.play_event(DR, s, ctx(event="claim_cut", claim="03A", card="L1"), claim_scenes=False) == []
    s = st(stage=2, round=3, note=DR.claims.index("11B") + 1)
    plays = D.play_event(DR, s, ctx(event="stage_open"), recalled="11B", claim_scenes=False)
    assert names(plays) == ["act1_open", "recall"] and plays[-1] == D.Play("claim_line", key="11B")
    assert {r.scene for r in DR.index if D.claim_level(r)} == \
        {r.scene for r in DR.index if r.kind == "prefix" or set(r.events) <= set(D.CLAIM_EVENTS)}


def test_retraction_card_strings():
    assert D.retract_loc("L1'") == {"label": "CARD_D01_L1R", "state": "CARD_D01_L1_RETRACT",
                                    "push": "CARD_D01_L1R_PUSH", "down": "CARD_D01_L1R_DOWN"}


def test_retraction_card_strings_without_loc(monkeypatch):
    """An older chapter data copy (no retract.loc): the conventional keys when they are strings, else the parent's."""
    monkeypatch.setattr(D, "_retract_data", lambda: {"L2'": {"id": "L2'", "parent": "L2"}})
    assert D.retract_loc("L2'") == {"label": "CARD_D01_L2R", "state": "CARD_D01_L2_RETRACT",
                                    "push": "CARD_D01_L2R_PUSH", "down": "CARD_D01_L2R_DOWN"}
    assert D.retract_loc("L2'", keys=frozenset()) == {"label": "CARD_D01_L2", "state": "CARD_D01_L2_RETRACT",
                                                      "push": "CARD_D01_L2_RETRACT", "down": ""}


def test_one_land_or_cut_scene_per_round():
    s = st(stage=1, round=2)
    assert names(D.play_event(DR, s, ctx(claim="W1A"))) == ["method_land_W1A"]
    assert names(D.play_event(DR, s, ctx(claim="05A"))) == []
    s.round = 3
    assert names(D.play_event(DR, s, ctx(claim="05A"))) == ["method_land_05A"]


def test_land_and_cut_versions_each_once():
    s = st(stage=1, round=1)
    assert names(D.play_event(DR, s, ctx(claim="06A"))) == ["method_land_06A"]
    s.round = 2
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="06A", card="L2"))) == ["method_cut_06A"]


def test_prefix_does_not_count_and_flag_set_this_round_blocks_it():
    s = st(stage=2, round=5, flags=[2, 0, 0])
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="03A", card="L1"))) == \
        ["act1_03A_callback", "act1_cut_03A"]
    s = st(stage=2, round=5, flags=[5, 0, 0])
    assert names(D.play_event(DR, s, ctx(event="claim_cut", claim="03A", card="L1"))) == ["act1_cut_03A"]


def test_refused_past_wins_over_full_and_noted_by_stage():
    i11 = DR.claims.index("11A") + 1
    s = st(stage=2, round=4, note=i11)
    assert names(D.play_event(DR, s, ctx(event="claim_refused", claim="01A", topic_closed=True))) == ["deflect_past"]
    assert names(D.play_event(DR, s, ctx(event="claim_refused", claim="08A"))) == ["deflect_full"]
    s = st(stage=1, round=1)
    assert names(D.play_event(DR, s, ctx(event="claim_noted", claim="11A"))) == ["deflect_method"]
    s = st(stage=2, round=4)
    assert names(D.play_event(DR, s, ctx(event="claim_noted", claim="08A"))) == ["deflect_opp"]


def test_opening_recall_and_land_noted_claim():
    s = st(stage=2, round=3, note=DR.claims.index("11B") + 1)
    plays = D.play_event(DR, s, ctx(event="stage_open"), recalled="11B")
    assert names(plays) == ["act1_open", "recall", "act1_land_11"]
    rec, land = plays[1], plays[2]
    assert rec.rows[0].args == (("claim", "CLM_D01_11B_SHORT"),)
    assert [x.line for x in land.rows] == [2, 3, 4, 5]                   # first line already said
    assert s.scene_round == 0                                             # the recall is not the round's scene
    # without a land scene: the claim's own line
    s = st(stage=3, round=6, note=DR.claims.index("09B") + 1)
    plays = D.play_event(DR, s, ctx(event="stage_open"), recalled="09B")
    assert names(plays) == ["final_open", "recall"] and plays[-1] == D.Play("claim_line", key="09B")
    # nothing noted: no recall
    s = st(stage=2, round=3)
    assert names(D.play_event(DR, s, ctx(event="stage_open"))) == ["act1_open"]


def test_stage_end_chain_does_not_cross_into_the_next_stage():
    s = st(stage=1, round=3, stages_won=1)
    plays = D.play_event(DR, s, ctx(event="stage_end", stage_won=True, thesis_broken=True))
    assert names(plays) == ["method_win"]                                # act1_open plays at stage_open
    assert [x.line for x in plays[0].rows] == [1, 3, 4, 5, 6, 7, 8]       # line 2 only when won by links


def test_final_open_rows_by_flag_and_stages_won():
    s = st(stage=3, round=5, stages_won=1)
    rows = [x.line for x in D.play_event(DR, s, ctx(event="stage_open"))[0].rows]
    assert rows == [2, 3, 8, 9, 11]                    # line 1 (the title card) deleted in design 0bbc7af
    s = st(stage=3, round=5, stages_won=2, flags=[0, 3, 0])
    rows = [x.line for x in D.play_event(DR, s, ctx(event="stage_open"))[0].rows]
    assert rows == [2, 3, 4, 5, 6, 7, 9, 10]


def test_keystone_scene_conditions_and_do_break():
    c50 = ctx(event="claim_dismantle", claim="06A", card="L2", opp_hp=115.0)
    c51 = replace(c50, opp_hp=116.0)
    for sw, c, want in ((0, c50, False), (1, c50, True), (1, c51, False), (1, replace(c51, off_guard=True), True)):
        s = st(stage=3, round=8, stages_won=sw)
        plays = D.play_event(DR, s, c, broke=want)
        assert (names(plays) == ["act3_dismantle_L2"]) == want
        if want:
            assert plays[0].rows[1].key == "CLM_D01_06A_LINE" and plays[-1] == D.Play("do", key="break", ok=True)


def test_timeout_scenes_and_line_continuation():
    s = st(stage=3, round=16)
    plays = D.play_event(DR, s, ctx(event="round_limit", player_pct=.5, opp_pct=.5))
    assert names(plays) == ["timeout_lose"] and plays[-1] == D.Play("line", key="SCR_D01_S07_L017")
    s = st(stage=3, round=16)
    plays = D.play_event(DR, s, ctx(event="round_limit", player_pct=.51, opp_pct=.5))
    assert names(plays) == ["timeout_win"] and plays[-1] == D.Play("line", key="SCR_D01_S07_L012")


def test_flags_from_lines_and_scenes_not_in_a_held_round():
    s = st(round=2)
    D.note_line(s, key="CARD_D01_L2_DOWN")
    assert s.flags[D.FLAG_INDEX["excuse_only_uncle"]] == 2
    s = st(round=3, held=1)
    D.note_line(s, key="CARD_D01_L1_RETRACT")
    assert s.flags == [0, 0, 0]
    s = st(round=6)
    D.note_line(s, scene="act1_win_links")
    assert s.flags[D.FLAG_INDEX["excuse_candle"]] == 0 and s.flags[D.FLAG_INDEX["excuse_unknown_codicil"]] == 6
    D.note_line(s, scene="act1_win_cut")
    assert s.flags[D.FLAG_INDEX["excuse_candle"]] == 6


def test_entry_sequence():
    s = st()
    D.apply_event(DR, s, {"kind": "entry_start"})
    assert names(D.play_event(DR, s, ctx(event="entry_start"))) == ["entry_open"]   # its next waits for the reason
    D.apply_event(DR, s, {"kind": "entry_reason", "reason": 1})
    assert names(D.play_event(DR, s, ctx(event="entry_reason"))) == ["entry_reason_1"]
    D.apply_event(DR, s, {"kind": "entry_wrong", "reason": 1})
    assert names(D.play_event(DR, s, ctx(event="entry_wrong"))) == ["entry_wrong"]
    D.apply_event(DR, s, {"kind": "entry_end", "won": False})
    assert names(D.play_event(DR, s, ctx(event="entry_end"))) == ["entry_lose"]   # method_open: at stage_open


def test_state_map_is_fixed():
    m = D.new_state(DR).to_map(DR)
    assert len(m) == 8 + len(DR.index) + len(D.FLAGS)
    assert all(isinstance(v, int) for v in m.values())


def test_every_term_code_is_named():
    assert set(D.TERM_NAMES) == set(range(1, 15))
    assert sorted(itertools.chain(D.BOOL_TERMS.values(), D.NUM_TERMS.values(), (D.T_PCT, D.T_FLAG, D.T_PLAYED))) \
        == list(range(1, 15))
