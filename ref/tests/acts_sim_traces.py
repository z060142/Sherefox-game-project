"""Replay the designers' forced-move traces of the staged debate through the model and compare.

Source: design repo commit daf4b61, ``v2/sim/traces/acts_0_7_1.json`` (rules 0.7.1, traces made with data b80cdc8), copied
byte-identical to ``tests/data/acts_0_7_1.json`` with its README. Both sides' moves are written out, so the
policy is bypassed (as in routes.py).

* strict fields (test_v2_acts_sim_traces.py fails on any difference): per round the source of the play, the noted
  and recalled claims, the stage's thesis status, the stage result, stages won, the stage-links and final-links
  counts, both chains (contents and order), his hand, the outcome; at the end win / loss and the grade.
* advisory fields (printed by ``uv run python tests/acts_sim_traces.py``): credibilities, psych values, his
  off-guard, her 失守 and 破竹 (the two base engines may read the core rules differently).

Trace conventions (README): a round's row is taken after settlement and before the stage change, so a link
recalled at the next stage's opening shows in ``player_chain`` from the next round on and is named in that round's
``recalled``; the endgame round is the separate ``endgame`` field.
"""

from __future__ import annotations

import json
from pathlib import Path

from sherefox_ref.v2 import known as K
from sherefox_ref.v2.data import load_chapter
from sherefox_ref.v2.model import (
    OA, PA, RES_HELD, RES_WON_LINKS, RES_WON_THESIS, SRC_NO_CLAIM, TH_CHAIN, TH_DOWN, TH_HAND, TH_UNSAID, Loadout,
    OpponentAction, PlayerAction, initial_state,
)
from sherefox_ref.v2.resolve import resolve_round

TRACES = Path(__file__).resolve().parent / "data" / "acts_0_7_1.json"
SOURCE_COMMIT = "daf4b61"  # design repo, v2/sim/traces/acts_0_7_1.json
NOTES = ("PN1", "PN2", "PN3", "PN4", "OBS01")  # phase_sim.py setup: check(path, notes="known")

PLAYER = {"議論": PA.ARGUE, "截斷": PA.INTERCEPT, "拆台": PA.DISMANTLE, "打迷糊仗": PA.STALL, "承受": PA.ACCEPT}
OPP = {"立論": OA.ATTACK, "強辯": OA.FORCE, "反駁": OA.REBUT, "周旋": OA.PARRY}
RESULT = {RES_WON_THESIS: "win_cut", RES_WON_LINKS: "win_links", RES_HELD: "lose"}
THESIS = {TH_UNSAID: "unsaid", TH_CHAIN: "on", TH_DOWN: "down", TH_HAND: "back_in_hand"}
STRICT = ("source", "noted", "recalled", "thesis", "stage_result", "stages_won", "stage_links", "final_links",
          "player_chain", "opp_chain", "opp_hand", "outcome")
ADVISORY = ("player_hp", "opp_hp", "P", "G", "A", "opp_off_guard", "player_off_balance", "momentum")


def load() -> list:
    return json.loads(TRACES.read_text(encoding="utf-8"))


def player_action(p: dict) -> PlayerAction:
    kind = PLAYER[p["action"]]
    return PlayerAction(kind, p.get("claim"), p.get("target"), bool(p.get("cover")))


def _outcome(ev: list, s) -> str | None:
    for e in ev:
        if e["kind"] == "ronpa":
            return "keystone" if e["via"] == "keystone" else "ronpa"
        if e["kind"] == "reverse_ronpa":
            return "reverse"
        if e["kind"] == "endgame" and e["trigger"] == "zero":
            return "zero"
        if e["kind"] == "debate_over":
            if e["reason"] == "round_limit":
                return "timeout_win" if e["outcome"] == "win" else "timeout_lose"
            if e["outcome"] == "loss" and e["reason"] == "zero":
                return "player_zero"
    return None


def view(before, after, ev: list, recalled: str | None) -> dict:
    """The trace's row for one round, from the model's states before and after it and its events."""
    a = before.ch.acts
    st = before.stage  # the row's stage: the one the round was played in
    final = st == a.final
    recall_now = [e["claim"] for e in ev if e["kind"] == "recall_land"]
    ended = next((e for e in ev if e["kind"] == "stage_end"), None)
    return {
        "noted": after.stage_noted[st - 1],
        "recalled": recalled,
        "thesis": THESIS[after.thesis[st - 1]],
        "stage_result": RESULT[after.stage_result[st - 1]] if ended else None,
        "stages_won": after.stages_won,
        "stage_links": after.links_from(st),
        "final_links": after.links_from(st) if final else None,
        "player_chain": [n.claim for n in after.player_chain if n.claim not in recall_now],
        "opp_chain": [n.card for n in after.opp_chain],
        "opp_hand": list(after.hand),
        "outcome": _outcome(ev, after),
        "player_hp": after.player_hp,
        "opp_hp": after.opp_hp,
        "P": after.psych_end[0], "G": after.psych_end[1], "A": after.psych_end[2],
        "opp_off_guard": after.broken_until >= after.round,
        "player_off_balance": after.shisshu,
        "momentum": after.hachiku,
    }


def replay(t: dict) -> dict:
    """Replay one trace. Returns {"rows": [(round, trace row, model row)], "result": (trace, model), "error": str}"""
    ch = load_chapter("d01s")
    lo = Loadout(tuple(t["carry"]), tuple(t["appraisals"]), NOTES)
    s = initial_state(lo, ch, t["entry"])
    rows, recalled, err = [], None, None
    for r in t["rounds"]:
        pa = player_action(r["player"])
        o = r["opponent"]
        oa = OpponentAction(OPP[o["action"]], o["card"])
        src = K.source_of(s, pa)
        try:
            s2, ev = resolve_round(s, pa, oa)
        except Exception as x:  # noqa: BLE001 - reported as a strict failure
            err = f"round {r['round']}: {type(x).__name__}: {x}"
            break
        m = view(s, s2, ev, recalled)
        m["source"] = None if src == SRC_NO_CLAIM else src
        recalled = next((e["claim"] for e in ev if e["kind"] == "recall_land"), None)
        rows.append((r["round"], r, m))
        s = s2
    eg = t.get("endgame")
    if err is None and eg and not s.outcome:
        if s.endgame is None:
            err = "the trace has an endgame round, the model does not"
        else:
            p = eg["player"]
            pa = PlayerAction(PA.CUT, p["claim"]) if p["action"] == "截斷" else PlayerAction(PA.ACCEPT)
            try:
                s, _ = resolve_round(s, pa, OpponentAction(OA.LAST, s.endgame["card"]))
            except Exception as x:  # noqa: BLE001
                err = f"endgame: {type(x).__name__}: {x}"
    res = t["result"]
    mine = {"win": s.outcome == "win", "grade": s.grade if s.outcome == "win" else None, "rounds": s.round - 1,
            "reason": s.end_reason, "last_card": None}
    return {"rows": rows, "result": (res, mine), "error": err, "state": s}


def strict_diffs(t: dict, rp: dict) -> list:
    out = []
    if rp["error"]:
        out.append((t["id"], None, "error", None, rp["error"]))
    for rnd, tr, m in rp["rows"]:
        for f in STRICT:
            if tr[f] != m[f]:
                out.append((t["id"], rnd, f, tr[f], m[f]))
    res, mine = rp["result"]
    if res["win"] != mine["win"]:
        out.append((t["id"], "end", "win", res["win"], mine["win"]))
    if res["grade"] != mine["grade"]:
        out.append((t["id"], "end", "grade", res["grade"], mine["grade"]))
    if res["rounds"] != mine["rounds"]:
        out.append((t["id"], "end", "rounds", res["rounds"], mine["rounds"]))
    return out


def advisory_diffs(t: dict, rp: dict) -> list:
    """(trace, field, first round where it differs, trace value, model value)."""
    out = []
    for f in ADVISORY:
        for rnd, tr, m in rp["rows"]:
            tv = tr["psy"][f] if f in ("P", "G", "A") else tr[f]
            mv = m[f]
            if isinstance(tv, (int, float)) and not isinstance(tv, bool):
                same = abs(float(tv) - float(mv)) < 0.01
            else:
                same = tv == mv
            if not same:
                out.append((t["id"], f, rnd, tv, mv))
                break
    return out


def main() -> int:
    total = 0
    for t in load():
        rp = replay(t)
        d = strict_diffs(t, rp)
        total += len(d)
        print(f"{t['id']}: strict {'PASS' if not d else 'FAIL'}  ({t['note']})")
        for x in d:
            print("   ", x)
    print()
    print("| trace | field | first round | trace | model |")
    print("| --- | --- | --- | --- | --- |")
    for t in load():
        for x in advisory_diffs(t, replay(t)):
            print("| " + " | ".join(str(v) for v in x) + " |")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
