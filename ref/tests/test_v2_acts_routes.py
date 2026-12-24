"""The staged routes (routes_acts.py): each plays as described, every move is one the opponent policy could make,
and ref/routes_acts.md is current."""

from pathlib import Path

import pytest

from sherefox_ref.v2.model import RES_HELD, RES_WON_LINKS, RES_WON_THESIS, TH_CHAIN
from sherefox_ref.v2.results import compute
from sherefox_ref.v2.routes_acts import ROUTES, markdown, replay

MD = Path(__file__).resolve().parents[1] / "routes_acts.md"


def evs(rp, kind):
    return [(i, e) for i, ev in enumerate(rp.events) for e in ev if e["kind"] == kind]


@pytest.mark.parametrize("name", list(ROUTES))
def test_route_plays_to_the_end_and_is_producible(name):
    rp = replay(name)
    assert len(rp.states) == len(ROUTES[name].rounds) + 1
    assert all(rp.producible[1:]), [i for i, p in enumerate(rp.producible) if p is False]
    assert rp.states[-1].outcome is not None


def test_route_1():
    rp = replay("1")
    s = rp.states[-1]
    assert s.stage_result == [RES_WON_THESIS, RES_WON_THESIS] and s.entry == 1
    (i, e), = evs(rp, "ronpa")
    assert e["via"] == "chain" and rp.states[i].links_from(3) == 1 and rp.states[i - 1].broken_now()
    assert compute(s).grade == 1


def test_route_2():
    rp = replay("2")
    assert rp.states[0].stage_limit == 2
    s = rp.states[-1]
    assert s.stage_result == [RES_HELD, RES_WON_LINKS]
    (i, e), = evs(rp, "keystone_break")
    assert e == {"kind": "keystone_break", "claim": "06A", "card": "L2", "via": "dismantle"}
    assert s.outcome == "win"


def test_route_3():
    rp = replay("3")
    (i, e), = evs(rp, "claim_noted")
    assert e["claim"] == "11A" and rp.states[i - 1].stage == 1
    (j, r), = evs(rp, "recall_land")
    assert r["claim"] == "11A" and r["stage"] == 2
    st = rp.states[5]  # after stage 2's last round
    assert st.stage_result[1] == RES_WON_LINKS
    assert [n.claim for n in rp.states[4].player_chain if n.stage == 2] == ["11A", "02A"]  # the recall is needed
    assert evs(rp, "last_card")[0][1]["cut"] is False  # the debate goes on after the endgame
    assert rp.states[-1].end_reason == "second_zero" and rp.states[-1].grade == 3


def test_route_4():
    rp = replay("4")
    reasons = [e["reason"] for _, e in evs(rp, "claim_blocked")]
    assert reasons == ["notebook_full", "notebook_full", "past"]


def test_route_5():
    rp = replay("5")
    s = rp.states[-1]
    assert s.stage_result == [RES_HELD, RES_HELD] and s.stages_won == 0
    assert not [e for _, e in evs(rp, "ronpa")]
    assert evs(rp, "endgame")[0][1]["trigger"] == "zero"
    assert s.outcome == "win" and s.grade == 4


def test_route_6_and_7_time_limit():
    a, b = replay("6").states[-1], replay("7").states[-1]
    assert (a.outcome, a.grade, a.end_reason) == ("win", 4, "round_limit")
    assert (b.outcome, b.end_reason) == ("loss", "round_limit")
    assert a.round - 1 == b.round - 1 == 16


def test_route_8():
    rp = replay("8")
    s5 = rp.states[5]
    assert s5.stage_result[1] == RES_WON_LINKS and s5.thesis[1] == TH_CHAIN
    plays = [i for i, (pa, oa, *_rest) in enumerate(ROUTES["8"].rounds, 1) if oa.card == "L1"]
    assert plays == [5, 9]  # played in stage 2, re-raised and played again in the final stage


def test_routes_md_is_current():
    assert MD.read_text(encoding="utf-8") == markdown(), "regenerate: uv run python -m sherefox_ref.v2.routes_acts"
