"""§16.10 進入事態 (entry.py): reasons in order, wrong picks counted, the same reason asked again, lost at
fail_at_wrong; the only consequence is the first stage's round limit."""

import pytest

from sherefox_ref.v2 import entry as E
from sherefox_ref.v2.data import load_chapter
from sherefox_ref.v2.model import IllegalAction, Loadout, initial_state

CH = load_chapter("d01s")


def kinds(ev):
    return [(e["kind"], e.get("reason")) for e in ev]


def test_entry_won_in_order():
    es, ev = E.play_answers(CH, ["ENT1", "ENT2", "ENT3"])
    assert es.result == "won" and es.wrong == 0
    assert kinds(ev) == [("entry_start", None), ("entry_reason", 1), ("entry_correct", 1), ("entry_reason", 2),
                         ("entry_correct", 2), ("entry_reason", 3), ("entry_correct", 3), ("entry_end", None)]
    assert E.first_stage_limit(CH, es.result) == 3


def test_wrong_pick_asks_the_same_reason_again():
    es, ev = E.play_answers(CH, ["ENT2", "ENT1", "ENT3", "ENT2", "ENT3"])
    assert es.result == "won" and es.wrong == 2
    assert kinds(ev)[1:5] == [("entry_reason", 1), ("entry_wrong", 1), ("entry_reason", 1), ("entry_correct", 1)]


def test_lost_at_three_cumulative_wrongs():
    es, ev = E.play_answers(CH, ["ENT2", "ENT1", "ENT1", "ENT2", "ENT1", "ENT3"])
    assert es.result == "lost" and es.wrong == 3 and es.reason == 2  # lost on the third reason
    assert ev[-1] == {"kind": "entry_end", "won": False, "wrong": 3}
    assert E.first_stage_limit(CH, "lost") == 2
    with pytest.raises(IllegalAction):
        E.answer(CH, es, "ENT1")


def test_entry_changes_only_the_first_stage_limit():
    lo = Loadout(("E03", "E04", "E05", "E06", "E07", "E08", "E10", "E11"), ("A01", "A04"))
    won, lost = initial_state(lo, CH, "won"), initial_state(lo, CH, "lost")
    assert (won.stage_limit, lost.stage_limit) == (3, 2)
    for f in ("player_hp", "opp_hp", "psych", "player_chain", "opp_chain", "round", "hand", "known"):
        assert getattr(won, f) == getattr(lost, f)
    assert CH.max_rounds == 16  # the whole-debate limit is unchanged


def test_unknown_card_and_unstaged_chapter():
    es, _ = E.start(CH)
    with pytest.raises(IllegalAction):
        E.answer(CH, es, "E01")
    with pytest.raises(IllegalAction):
        E.start(load_chapter())
