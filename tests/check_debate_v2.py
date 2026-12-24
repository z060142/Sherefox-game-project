# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Golden check of the v2 debate engine of D01 (flows/d01_debate_engine.xtflow) against the reference model
ref/src/sherefox_ref/v2 (docs/debate-engine-v2.md §6).

Usage (from the project root):
    uv run tests/check_debate_v2.py [--variant d01|d01s] [--seeds K] [--route NAME ...] [--no-play] [--keep DIR]
                                    [--verbose]

1. regenerates the engine (tools/gen_debate_v2.py),
2. routes A-D (ref routes.py, read at run time): the forced replays through ref resolve_round give the expected
   state and events after each round,
3. seeded full-policy runs: ref play.play(loadout, seed) for debate seeds 1..K and every route loadout (ref draws
   from its own port of atrium.rng.stream, rng.DebateRng; the harness gives the engine the same seed through
   world.d1Seed, docs/debate-engine-v2.md §3.4), plus seeded fuzz runs: the same opponent, the player a seeded
   random.Random picking any action ref accepts
   (拆台, 援護, the endgame and §7.5 choices included), and three extra carry sets (EXTRA_LOADOUTS),
4. writes one headless harness project per job into a temporary directory (engine flow and tables copied in, a
   driver flow and its input table generated), runs them in parallel, and compares per round: every ref State field
   (encoded state map and the list mirrors), the event records, the claim list, the opponent's decision and tell
   for the next round, and at the end the result (grade, truth, reputation items, favour).
--variant d01s checks the staged engine (flows/d01s_debate_engine.xtflow, docs/debate-engine-v2.md §10.10) the same
way: the eight routes of ref routes_acts.py (each preceded by a §16.10 entry run), the scripted runs
(STAGED_SCRIPTED), ref play.play(..., data="d01s") and random-legal-move runs over five carry sets x both entry
results, adding the §16 state fields, the new event records, d1sClaimSource / d1sTable / d1sBag, the stage outputs
and the entry steps to the comparison, and printing a coverage table of the staged rules (any item at 0 fails a
full run).
Prints PASS / FAIL per route and per run with the first diverging round and field. Exit 0 when all pass.
Every temporary file lives under one TemporaryDirectory and is removed at the end.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "ref" / "src"))

import gen_debate_v2 as G  # noqa: E402
from v2trace import Emitter, T  # noqa: E402
from xt_cli import EXE, XTFRAME  # noqa: E402
from sherefox_ref.v2 import known as K  # noqa: E402
from sherefox_ref.v2 import play as P  # noqa: E402
from sherefox_ref.v2 import results as RS  # noqa: E402
from sherefox_ref.v2 import epilogue as EP  # noqa: E402
from sherefox_ref.v2 import routes as RT  # noqa: E402
from sherefox_ref.v2.model import PA, IllegalAction, Loadout, PlayerAction, initial_state  # noqa: E402
from sherefox_ref.v2.policy import RngChooser, decide  # noqa: E402
from sherefox_ref.v2.resolve import resolve_round  # noqa: E402
from sherefox_ref.v2.rng import DebateRng, Stream  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2 import entry as EN  # noqa: E402
from sherefox_ref.v2 import legal as LG  # noqa: E402
from sherefox_ref.v2.data import load_chapter  # noqa: E402
from sherefox_ref.v2.resolve import debate_start_events  # noqa: E402

H_PERIOD = 4
VERBOSE = False

# --------------------------------------------------------------------------------------------- the UI's seed


class GlobalRng:
    """Python port of XTAtrium.Core.Rng, the simulation's global stream (xoshiro128** 1.1, seed expanded by
    SplitMix64; NextFloat as atrium.rng pushes it). Only used to predict the debate seed the debate UI draws."""

    def __init__(self, seed: int):
        self.s = Stream(seed)

    def next_float(self) -> float:
        return (self.s.next_u32() >> 8) * (1.0 / (1 << 24))


def ui_debate_seed(run_seed: int, draws_before: int = 0) -> int:
    """The seed flows/d01_debate_ui.xtflow gives the engine when the debate starts: floor(u * 2^24) of the next
    atrium.rng value (docs/flows.md §4.12), `draws_before` global draws into a run with seed `run_seed`."""
    g = GlobalRng(run_seed)
    for _ in range(draws_before):
        g.next_float()
    return math.floor(g.next_float() * (1 << 24))


# --------------------------------------------------------------------------------------------- expected side

def g6(v) -> str:
    if isinstance(v, bool):
        return "1" if v else "0"
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        return "%.6g" % v
    return str(v)


def rec(*parts) -> str:
    return "|".join(g6(p) for p in parts)


def ref_records(events: list, before, after=None) -> list[str]:
    ch = before.ch
    chain = [n.claim for n in before.player_chain]
    said = list(before.record)
    if after is not None and before.staged:
        # staged: a recalled claim's red crack also sees what was said earlier in the same lock
        said += [r for r in after.record[len(before.record):] if r.use != "recall"]
    out = []
    for e in events:
        k = e["kind"]
        if k in STAGED_EVENTS:
            out.append(staged_record(e))
            if k == "recall_land":
                chain.append(e["claim"])
            continue
        if k == "round":
            out.append(rec("round", e["round"]))
        elif k == "player_damage":
            out.append(rec("pDmg", e["amount"], e["cause"], e["hp"]))
        elif k == "opp_damage":
            out.append(rec("oDmg", e["amount"], e["cause"], e["hp"]))
        elif k == "opp_heal":
            out.append(rec("oHeal", e["before"], e["hp"]))
        elif k == "heal_void":
            out.append("healVoid")
        elif k == "reraise":
            out.append(rec("reraise", e["card"]))
        elif k == "psych_event":
            out.append(rec("psych", e["event"], *e["delta"], *e["psych"]))
        elif k == "opp_attach":
            out.append(rec("oAttach", e["card"], e["combo"]))
        elif k == "player_attach":
            f = e["factors"]
            prev = chain[-1] if "continuation" in f and chain else ""
            out.append(rec("pAttach", e["claim"], e["combo"], e["damage"], f["base"], f["combo"],
                           f.get("continuation", 1), f.get("reraise", 1), f["hachiku"], f.get("broken", 1), prev))
            chain.append(e["claim"])
        elif k == "red_crack":
            excl = set(ch.claims[e["claim"]].exclusive)
            with_ = next((r.claim for r in said if r.claim in excl), "")
            out.append(rec("redCrack", e["claim"], with_))
            out += [rec("redCrackRemoved", c) for c in chain if c in e["removed"]]
            chain = [c for c in chain if c not in e["removed"]]
        elif k == "exposed":
            out.append(rec("exposed", e["claim"]))
        elif k == "refuted":
            out.append(rec("refuted", e["claim"], e["line"], e["reveals"]))
        elif k == "blocked":
            out.append(rec("blocked", e["claim"]))
        elif k == "intercept":
            out.append(rec("intercept", e["claim"], e["card"], e["ok"], e.get("keystone", False),
                           e.get("blocked_by_parry", False)))
        elif k == "broken":
            out.append(rec("broken", e["cause"], e["until"]))
        elif k == "dismantle":
            out.append(rec("dismantle", e["claim"], e["card"], e["ok"]))
        elif k == "stall":
            out.append(rec("stall", e["vs"], e["repeat"]))
        elif k == "guard_saved":
            out.append(rec("guardSaved", e["hp"]))
        elif k == "hachiku":
            out.append(rec("hachiku", e["before"], e["after"]))
        elif k == "shisshu":
            out.append(rec("shisshu", e["on"]))
        elif k == "threshold_crossed":
            out.append(rec("crossed", e["stat"]))
        elif k == "debate_over":
            out.append(rec("over", e["outcome"], e["grade"], e["reason"]))
        elif k == "reverse_ronpa":
            out.append("reverseRonpa")
            out += [rec("reverseRonpaNode", c) for c in e["chain"]]
        elif k == "ronpa":
            out.append(rec("ronpa", e["via"]))
            out += [rec("ronpaNode", c) for c in e["chain"]]
        elif k == "endgame":
            out.append(rec("endgame", e["trigger"], e["cracks"]))
        elif k == "last_card":
            if e["cut"]:
                out.append(rec("lastCard", e["card"], 1, 0, 0, 0))
            elif e.get("dying"):
                out.append(rec("lastCard", e["card"], 0, 1, 0, 0))
            else:
                out.append(rec("lastCard", e["card"], 0, 0, e["damage"], e["opp_hp"]))
                out += [rec("lastCardRemoved", c) for c in chain if c in e["removed"]]
        elif k == "last_stand":
            if e["ok"]:
                out.append(rec("lastStand", e["claim"], e["target"], 1, e["hp"]))
                out += [rec("lastStandDestroyed", c) for c in e["destroyed"]]
            else:
                out.append(rec("lastStand", e["claim"], e["target"] or "", 0, 0))
        elif k == "rule3_armed":
            out.append("rule3Armed")
        else:
            raise SystemExit(f"unmapped ref event {k}")
    return out


STAGED_EVENTS = {
    # ref event kind -> (record kind, fields): §16 (docs/debate-engine-v2.md §10.5)
    "stage_open": ("stageOpen", ("stage", "issue", "final", "limit", "thesis")),
    "claim_noted": ("claimNoted", ("claim", "stage", "belongs", "use")),
    "claim_blocked": ("claimBlocked", ("claim", "stage", "belongs", "use", "reason")),
    "rebut_void": ("rebutVoid", ()),
    "recall_land": ("recall", ("claim", "stage", "soph", "crack")),
    "recall_void": ("recallVoid", ("claim",)),
    "claim_land": ("claimLand", ("claim", "stage")),
    "claim_cut": ("claimCut", ("claim", "card", "stage")),
    "claim_dismantle": ("claimDismantle", ("claim", "card", "stage")),
    "thesis_void": ("thesisVoid", ("card", "stage")),
    "retract_card": ("retractCard", ("card", "of")),
    "card_dropped": ("cardDropped", ("card", "reason", "@where")),
    "stage_end": ("stageEnd", ("stage", "issue", "result", "won", "thesis_broken", "links", "stages_won")),
    "keystone_break": ("keystoneBreak", ("claim", "card", "via")),
    "round_limit": ("roundLimit", ("player_pct", "opp_pct", "ahead")),
    "entry_start": ("entryStart", ()),
    "entry_reason": ("entryReason", ("reason",)),
    "entry_correct": ("entryCorrect", ("reason", "card")),
    "entry_wrong": ("entryWrong", ("reason", "card", "wrong")),
    "entry_end": ("entryEnd", ("won", "wrong")),
}


def staged_record(e: dict) -> str:
    kind, fields = STAGED_EVENTS[e["kind"]]
    vals = []
    for f in fields:
        if f == "@where":  # card_dropped: the stage won, or the claim that landed
            vals.append(e["stage"] if e["reason"] == "stage_won" else e["claim"])
        else:
            vals.append(e[f])
    return rec(kind, *vals)


def opt_idx(lst, x) -> int:
    return lst.index(x) + 1 if x is not None else 0


def ref_view(s) -> dict:
    """Every ref State field the engine models, in ref terms."""
    ch = s.ch
    once = {c for c in G.CLAIMS if ch.claims[c].psych is not None and ch.claims[c].psych_once}
    eg = s.endgame
    return {
        "round": s.round, "player_hp": s.player_hp, "opp_hp": s.opp_hp,
        "player_chain": [(n.claim, n.cracked) for n in s.player_chain], "opp_chain": [n.card for n in s.opp_chain],
        "player_combo": s.player_combo, "opp_combo": s.opp_combo, "hachiku": s.hachiku,
        "broken_until": s.broken_until, "shisshu": s.shisshu, "psych": list(s.psych), "psych_end": list(s.psych_end),
        "over": list(s.over), "crossed": list(s.crossed), "known": sorted(s.known),
        "record": [rec(r.round, r.claim, r.use, r.soph, r.crack, r.true) for r in s.record],
        "cracks": s.cracks, "denials": s.denials, "voided": sorted(s.voided),
        "knocked_claims": sorted(c for c in s.knocked_claims if c in ch.claims),
        "psych_used": sorted(c for c in s.psych_used if c in once),
        "hand": list(s.hand), "reraised": list(s.reraised), "knocked": list(s.knocked), "picked": sorted(s.picked),
        "reserved_last": s.reserved_last, "endgame": None if eg is None else (eg["trigger"], eg["card"], eg["dying"]),
        "ronpa_done": s.ronpa_done, "reversed": s.reversed, "player_locked": s.player_locked,
        "rule3_fired": s.rule3_fired, "rule3_pending": s.rule3_pending, "next_clear": s.next_clear,
        "no_intercept_round": s.no_intercept_round, "stall_streak": s.stall_streak, "stalls": s.stalls,
        "catch_card": s.catch_card, "catch_next": s.catch_next, "next_unfav": s.next_unfav,
        "few_fired": s.few_fired, "history": [a.value for a in s.opp_history[-2:]],
        "flag_player_soph": s.flag_player_soph, "flag_knocked_lie": s.flag_knocked_lie,
        "flag_hit_player": s.flag_hit_player, "guard_used": s.guard_used, "privates": s.privates,
        "psych_card_uses": s.psych_card_uses, "both_zero": s.both_zero, "last_card_used": s.last_card_used,
        "outcome": s.outcome, "grade": s.grade, "end_reason": s.end_reason,
    } | (staged_ref_view(s) if s.staged else {})


def staged_ref_view(s) -> dict:
    return {"player_chain": [(n.claim, n.cracked, n.stage) for n in s.player_chain], "entry": s.entry,
            "stage": s.stage, "stage_round": s.stage_round, "stage_limit": s.stage_limit,
            "stage_result": list(s.stage_result), "stage_noted": list(s.stage_noted), "thesis": list(s.thesis),
            "note": s.note, "stages_won": s.stages_won, "stage_spoke": s.stage_spoke, "pend_down": s.pend_down}


def staged_engine_view(m: dict) -> dict:
    CL = G.CL

    def claim(v):
        return CL[int(v) - 1] if v else None
    pcs = sorted((m[f"pc_{G.ck(c)}"], c) for c in CL if m.get(f"pc_{G.ck(c)}", 0) > 0)
    fin = G.NFIN
    return {"player_chain": [(c, bool(m[f"pk_{G.ck(c)}"]), int(m[f"pst_{G.ck(c)}"])) for _, c in pcs],
            "entry": int(m["ent"]), "stage": int(m["stg"]), "stage_round": m["sr"], "stage_limit": m["sl"],
            "stage_result": [int(m[f"res{i}"]) for i in range(1, fin)],
            "stage_noted": [claim(m[f"nt{i}"]) for i in range(1, fin + 1)],
            "thesis": [int(m[f"th{i}"]) for i in range(1, fin + 1)], "note": claim(m["nb"]),
            "stages_won": m["sw"], "stage_spoke": m["ssp"], "pend_down": bool(m["pdn"])}


def engine_view(m: dict) -> dict:
    """The same fields decoded from the engine's state map."""
    CK, CL = G.CK, G.CL

    def card(v):
        return CK[int(v) - 1] if v else None

    def order(prefix, ids, key=G.kid):
        got = [(m[f"{prefix}_{key(i)}"], i) for i in ids if m.get(f"{prefix}_{key(i)}", 0) > 0]
        return [i for _, i in sorted(got)]

    eg = int(m["eg"])
    hist = [G.OA_NAMES[int(v) - 1] for v in (m["h2"], m["h1"]) if v]
    return {
        "round": m["r"], "player_hp": m["php"], "opp_hp": m["ohp"],
        "player_chain": [(c, bool(m[f"pk_{G.ck(c)}"])) for c in order("pc", CL, G.ck)],
        "opp_chain": order("oc", G.HAND_CARDS), "player_combo": m["pcb"], "opp_combo": m["ocb"],
        "hachiku": m["hk"], "broken_until": m["bu"], "shisshu": bool(m["ss"]),
        "psych": [m["p0"], m["p1"], m["p2"]], "psych_end": [m["e0"], m["e1"], m["e2"]],
        "over": [bool(m[f"o{i}"]) for i in range(3)], "crossed": [bool(m[f"cr{i}"]) for i in range(3)],
        "known": sorted(k for k in G.KNOWN if m[G.kn_key(k)]),
        "record": None,  # from the d1Record mirror
        "cracks": m["cracks"], "denials": m["den"],
        "voided": sorted(c for c in G.CLAIMS if m.get(f"vd_{c}")),
        "knocked_claims": sorted(c for c in G.CLAIMS if m[f"kc_{c}"]),
        "psych_used": sorted(c for c in G.CLAIMS if m.get(f"pu_{c}")),
        "hand": order("hd", G.HAND_CARDS), "reraised": order("rr", G.LIE_CARDS), "knocked": order("kk", G.LIE_CARDS),
        "picked": sorted(e for e in G.PICK_EV if m[f"pe_{e}"]), "reserved_last": card(m["rl"]),
        "endgame": None if eg == 0 else (G.TRIGGERS[eg], card(m["egc"]), bool(m["egd"])),
        "ronpa_done": bool(m["rdn"]), "reversed": bool(m["rev"]), "player_locked": bool(m["pl"]),
        "rule3_fired": bool(m["r3f"]), "rule3_pending": bool(m["r3p"]), "next_clear": bool(m["nclr"]),
        "no_intercept_round": m["nir"], "stall_streak": m["sstk"], "stalls": m["stalls"],
        "catch_card": card(m["cc"]), "catch_next": card(m["cn"]), "next_unfav": bool(m["nu"]),
        "few_fired": bool(m["few"]), "history": hist, "flag_player_soph": bool(m["fps"]),
        "flag_knocked_lie": card(m["fkl"]), "flag_hit_player": bool(m["fhp"]), "guard_used": bool(m["gu"]),
        "privates": m["priv"], "psych_card_uses": m["pcu"], "both_zero": bool(m["bz"]),
        "last_card_used": bool(m["lcu"]),
        "outcome": [None, "win", "loss"][int(m["out"])], "grade": int(m["grade"]) if m["out"] else None,
        "end_reason": G.REASONS[int(m["why"])] or None,
    } | (staged_engine_view(m) if G.STAGED else {})


def ref_decision(d) -> dict | None:
    if d is None:
        return None
    t = d.tell
    return {"action": d.action.kind.value, "card": d.action.card, "tell_card": t.card if t else None,
            "clarity": t.clarity.value if t else None, "shown": [a.value for a in t.shown] if t else [],
            "star": t.star.value if t and t.star else None, "partial": bool(t.partial) if t else False,
            "rule": d.rule or 0, "forced": d.forced if d.forced not in (None,) else ""}


def engine_decision(m: dict) -> dict:
    def act(v):
        return G.OA_NAMES[int(v) - 1] if v else None
    a = act(m["da"])
    clear_tell = a != "none"
    shown = [act(m["ds1"])] + ([act(m["ds2"])] if m["ds2"] else [])
    forced = G.FORCED[int(m["dfo"])]
    return {"action": a, "card": G.CK[int(m["dc"]) - 1] if m["dc"] else None,
            "tell_card": G.CK[int(m["dtc"]) - 1] if m["dtc"] and clear_tell else None,
            "clarity": ("vague" if m["dcl"] else "clear") if clear_tell else None,
            "shown": shown if clear_tell else [], "star": act(m["dst"]), "partial": bool(m["dp"]),
            "rule": int(m["drl"]), "forced": forced}


def ref_claims(s) -> tuple[list, dict]:
    views = K.claim_list(s)
    return [v.id for v in views], {v.id: (v.soph, v.red_crack, v.standing) for v in views}


def ref_result(s) -> dict:
    r = RS.compute(s)
    e = EP.epilogue(s)
    return {"s08": list(e.s08), "s09": list(e.s09), "s10": list(e.s10), "rep_names": [n for n, _ in r.reputation],
            "truth": r.truth, "rep": [f"{n}|{d}" for n, d in r.reputation], "delta": r.reputation_delta,
            "after": r.reputation_after, "next_hp": r.next_start_hp, "favour": [f"{w}|{d}" for w, d in r.favour],
            "note": r.note_version, "paper": r.newspaper, "false": len(r.false_claims), "key_left": len(r.key_left),
            "grade": r.grade, "reason": r.reason, "rounds": r.rounds}


def engine_result(m: dict, lists: dict) -> dict:
    return {"s08": lists.get(f"{G.PX}EpS08", []), "s09": lists.get(f"{G.PX}EpS09", []), "s10": lists.get(f"{G.PX}EpS10", []),
            "rep_names": lists.get(f"{G.PX}EpRep", []),
            "truth": m["truth"], "rep": lists.get(f"{G.PX}Rep", []), "delta": m["rdl"], "after": m["rpa"],
            "next_hp": m["nhp"], "favour": lists.get(f"{G.PX}Favour", []), "note": G.NOTES[int(m["note"])],
            "paper": G.PAPERS[int(m["paper"])], "false": m["nfc"], "key_left": m["kl"], "grade": int(m["grade"]),
            "reason": G.REASONS[int(m["why"])], "rounds": m["r"] - 1}


# --------------------------------------------------------------------------------------------- jobs

class Debate:
    def __init__(self, name, loadout, steps, start_decision, start_state, seed):
        self.name, self.loadout, self.steps, self.seed = name, loadout, steps, seed
        self.start_decision, self.start_state = start_decision, start_state
        # steps: [(player action, override opponent action or None, state before, state after, events, decision)]


def route_debates(names) -> list[Debate]:
    """Each route is one debate with its own seed (the AI still decides every round; the harness overrides it)."""
    out = []
    for k, name in enumerate(names):
        seed = 1000 + k
        ch = RngChooser(DebateRng(seed))
        route = RT.ROUTES[name]
        s = initial_state(route.loadout)
        d0 = decide(s, ch)
        steps = []
        for pa, oa, _t in route.rounds:
            if s.outcome:
                break
            s2, ev = resolve_round(s, pa, oa)
            d = decide(s2, ch) if not s2.outcome else None
            steps.append((pa, oa, s, s2, ev, d))
            s = s2
        out.append(Debate(f"route {name}", route.loadout, steps, d0, initial_state(route.loadout), seed))
    return out


# extra carry sets besides the four route loadouts (model.Loadout; validated by ref initial_state)
EXTRA_LOADOUTS = {
    "min": Loadout(("E03", "E09", "E12"), (), (), warmup="fail"),
    "psych": Loadout(("P1", "E02", "E03", "E04", "E06", "E07", "E08", "E09", "E10"), ("A02", "A04"),
                     ("PN3", "PN4", "OBS01"), warmup="pass_clean"),
    "liars": Loadout(("E01", "E04", "E05", "E06", "E07", "E09", "E11", "E12", "P1"), ("A01",), ("PN1",)),
}


def loadouts() -> dict:
    out = {n: r.loadout for n, r in RT.ROUTES.items()}
    out.update(EXTRA_LOADOUTS)
    return out


def fuzz_debate(name, loadout, seed) -> Debate:
    """Opponent: ref policy on the debate's streams (debate seed `seed`). Player: random legal actions (including
    拆台, 援護, the endgame and §7.5 choices) from a seeded random.Random; legality = ref resolve_round does not
    raise."""
    py = random.Random(seed * 7919 + len(loadout.carried))
    ch = RngChooser(DebateRng(seed))
    s = s0 = initial_state(loadout)
    d = d0 = decide(s, ch)
    steps = []
    for _ in range(40):
        if s.outcome:
            break
        views = [v.id for v in K.claim_list(s)]
        cands = []
        if s.player_locked:
            for c in views:
                for t in [None] + [n.card for n in s.opp_chain]:
                    cands.append(PlayerAction(PA.LAST_STAND, c, t))
            cands.append(PlayerAction(PA.ACCEPT))
        elif s.endgame:
            cands = [PlayerAction(PA.CUT, c) for c in views] + [PlayerAction(PA.ACCEPT)]
        else:
            guard = (not s.guard_used) and py.random() < 0.25
            for c in views:
                cands.append(PlayerAction(PA.ARGUE, c, guard=guard))
                cands.append(PlayerAction(PA.INTERCEPT, c, guard=guard))
                for n in s.opp_chain:
                    cands.append(PlayerAction(PA.DISMANTLE, c, n.card, guard=guard))
            cands += [PlayerAction(PA.STALL, guard=guard)] * 3
        py.shuffle(cands)
        for pa in cands:
            try:
                s2, ev = resolve_round(s, pa, d.action)
                break
            except IllegalAction:
                continue
        else:
            raise SystemExit(f"{name}: no legal action")
        dn = decide(s2, ch) if not s2.outcome else None
        steps.append((pa, None, s, s2, ev, dn))
        s, d = s2, dn
    return Debate(name, loadout, steps, d0, s0, seed)


def play_debate(name, loadout, seed) -> Debate:
    """ref play.play(loadout, seed) (debate seed `seed`), plus the full states for the field comparison."""
    trace = P.play(loadout, seed)
    ch = RngChooser(DebateRng(seed))
    s = initial_state(loadout)
    s0 = s
    steps = []
    d = decide(s, ch)
    d0 = d
    for i in range(40):
        if s.outcome:
            break
        pa = P.bot(s, d.tell)
        s2, ev = resolve_round(s, pa, d.action)
        dn = decide(s2, ch) if not s2.outcome else None
        steps.append((pa, None, s, s2, ev, dn))
        if trace[i]["events"] != ev or trace[i]["player"]["claim"] != pa.claim:
            raise SystemExit(f"{name}: the check's replay differs from ref play.play at round {i + 1}")
        s, d = s2, dn
    if len(steps) != len(trace):
        raise SystemExit(f"{name}: replay length {len(steps)} != play.play {len(trace)}")
    return Debate(name, loadout, steps, d0, s0, seed)


# --------------------------------------------------------------------------------------------- staged jobs (d01s)

STAGED_CARRY = {  # ref tests/test_v2_acts_play.py CARRY
    "full": Loadout(("E03", "E04", "E05", "E06", "E07", "E08", "E10", "E11"), ("A01", "A04"), RA.NOTES),
    "psych": Loadout(("E02", "E03", "E04", "E06", "E08", "E09", "E10", "P1"), ("A02",), ("PN3", "OBS01")),
    "min": Loadout(("E03", "E08", "E11"), (), ()),
    "clock": Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E12"), ("A01", "A02"), RA.NOTES),
    "liars": Loadout(("E02", "E04", "E09", "E10", "E11", "E12"), ("A04",), ("PN4",)),
}


def entry_run(ch, result: str, py: random.Random) -> tuple[list, list]:
    """Picks for the §16.10 entry that end `result` (won with 0..fail_at - 1 wrong picks, lost with fail_at), and
    the ref steps [(EntryState, events)] after the start and after each pick."""
    e = ch.acts.entry
    budget = py.randrange(e.fail_at) if result == "won" else e.fail_at
    es, ev = EN.start(ch)
    steps, picks = [(es, ev)], []
    while es.result is None:
        right = e.reasons[es.reason][1]
        last = es.reason == len(e.reasons) - 1
        wrong = budget > 0 and (py.random() < 0.5 or (result == "lost" and last))
        card = py.choice([c for c in e.cards if c != right]) if wrong else right
        budget -= wrong
        es, ev = EN.answer(ch, es, card)
        steps.append((es, ev))
        picks.append(card)
    if es.result != result:
        raise SystemExit(f"entry picks {picks} end {es.result}, not {result}")
    return picks, steps


def staged_debate(name, loadout, steps, d0, s0, seed, entry, py) -> Debate:
    d = Debate(name, loadout, steps, d0, s0, seed)
    d.entry = entry
    d.entry_picks, d.entry_steps = entry_run(s0.ch, entry, py)
    d.start_events = debate_start_events(s0)
    return d


def staged_route_debates(names) -> list[Debate]:
    ch = load_chapter("d01s")
    out = []
    for k, name in enumerate(names):
        seed = 2000 + k
        chooser = RngChooser(DebateRng(seed))
        route = RA.ROUTES[name]
        s = s0 = initial_state(route.loadout, ch, route.entry)
        d0 = decide(s, chooser)
        steps = []
        for pa, oa, _t in route.rounds:
            if s.outcome:
                break
            s2, ev = resolve_round(s, pa, oa)
            d = decide(s2, chooser) if not s2.outcome else None
            steps.append((pa, oa, s, s2, ev, d))
            s = s2
        out.append(staged_debate(f"route {name}", route.loadout, steps, d0, s0, seed, route.entry,
                                 random.Random(seed)))
    return out


# Scripted staged runs for what the eight routes and the seeded runs do not reach (docs/debate-engine-v2.md §10.10):
# a forced prefix (every move one the AI can produce in that state), then the ref bot against the AI to the end.
STAGED_SCRIPTED = {
    # stage 1 won by links (L2 stays on his chain), stage 2 too; in the final stage L2 is dismantled while (c)
    # fails, re-raised by his 周旋, and cut once he is off guard: the keystone break by a cut
    "keystone cut": (Loadout(RA.FULL, ("A01", "A04"), RA.NOTES), "won", (
        (RA.argue("01C"), RA.opp(RA.AT, "F1")), (RA.argue("05A"), RA.opp(RA.PR)), (RA.stall(), RA.opp(RA.AT, "L2")),
        (RA.argue("03A"), RA.opp(RA.AT, "F2")), (RA.argue("04A"), RA.opp(RA.PR)), (RA.stall(), RA.opp(RA.AT, "L1")),
        (RA.dismantle("01A", "L2"), RA.opp(RA.PR)), (RA.stall(), RA.opp(RA.AT, "L5")),
        (RA.argue("08A"), RA.opp(RA.AT, "L4")), (RA.stall(), RA.opp(RA.RE)), (RA.cut("06A"), RA.opp(RA.AT, "L2")))),
    # both theses cut (L2', L1' enter his hand), the final thesis L5 cut (void at once, L5' enters his hand); he
    # then plays the three retraction cards in hand order
    "retractions": (Loadout(RA.FULL, ("A01", "A04"), RA.NOTES), "won", (
        (RA.stall(), RA.opp(RA.AT, "F1")), (RA.cut("01A"), RA.opp(RA.FO, "L2")), (RA.stall(), RA.opp(RA.AT, "F2")),
        (RA.cut("11B"), RA.opp(RA.AT, "L1")), (RA.cut("10A"), RA.opp(RA.FO, "L5")), (RA.stall(), RA.opp(RA.AT, "L4")),
        (RA.argue("04A"), RA.opp(RA.AT, "L2'")), (RA.argue("03A"), RA.opp(RA.FO, "L1'")),
        (RA.argue("08A"), RA.opp(RA.AT, "L5'")), (RA.stall(), RA.opp(RA.FO, "U1")))),
}


def staged_scripted_debates() -> list[Debate]:
    ch = load_chapter("d01s")
    out = []
    for k, (name, (lo, entry, rounds)) in enumerate(STAGED_SCRIPTED.items()):
        seed = 3000 + k
        chooser = RngChooser(DebateRng(seed))
        s = s0 = initial_state(lo, ch, entry)
        d = d0 = decide(s, chooser)
        steps = []
        for i in range(40):
            if s.outcome:
                break
            if i < len(rounds):
                pa, oa = rounds[i]
                if not any(kd == oa.kind and c == oa.card for kd, c, _ in RA.possible_decisions(s)):
                    raise SystemExit(f"scripted {name}: round {i + 1}: the AI cannot play {oa}")
            else:
                pa, oa = P.bot(s, d.tell), None
            s2, ev = resolve_round(s, pa, oa or d.action)
            dn = decide(s2, chooser) if not s2.outcome else None
            steps.append((pa, oa, s, s2, ev, dn))
            s, d = s2, dn
        out.append(staged_debate(f"scripted {name}", lo, steps, d0, s0, seed, entry, random.Random(seed)))
    return out


def staged_play_debate(name, loadout, seed, entry) -> Debate:
    """ref play.play(loadout, seed, data="d01s", entry=entry), replayed with the full states."""
    ch = load_chapter("d01s")
    trace = P.play(loadout, seed, data="d01s", entry=entry)
    chooser = RngChooser(DebateRng(seed))
    s = s0 = initial_state(loadout, ch, entry)
    d = d0 = decide(s, chooser)
    steps = []
    for i in range(40):
        if s.outcome:
            break
        pa = P.bot(s, d.tell)
        s2, ev = resolve_round(s, pa, d.action)
        dn = decide(s2, chooser) if not s2.outcome else None
        steps.append((pa, None, s, s2, ev, dn))
        if trace[i + 1]["events"] != ev or trace[i + 1]["player"]["claim"] != pa.claim:
            raise SystemExit(f"{name}: the check's replay differs from ref play.play at round {i + 1}")
        s, d = s2, dn
    if len(steps) != len(trace) - 1:
        raise SystemExit(f"{name}: replay length {len(steps)} != play.play {len(trace) - 1}")
    return staged_debate(name, loadout, steps, d0, s0, seed, entry, random.Random(seed * 31 + len(loadout.carried)))


def staged_fuzz_debate(name, loadout, seed, entry) -> Debate:
    """Opponent: ref policy on the debate's streams. Player: a seeded random pick among every command ref accepts
    (legal.legal_moves: the table and the bag, so noted and blocked plays, every dismantle target, cover, the
    endgame and §7.5 choices)."""
    ch = load_chapter("d01s")
    py = random.Random(seed * 7919 + len(loadout.carried) + (13 if entry == "lost" else 0))
    chooser = RngChooser(DebateRng(seed))
    s = s0 = initial_state(loadout, ch, entry)
    d = d0 = decide(s, chooser)
    steps = []
    for _ in range(40):
        if s.outcome:
            break
        moves = LG.legal_moves(s)
        py.shuffle(moves)
        for pa in moves:
            try:
                s2, ev = resolve_round(s, pa, d.action)
                break
            except IllegalAction:
                continue
        else:
            raise SystemExit(f"{name}: no legal action")
        dn = decide(s2, chooser) if not s2.outcome else None
        steps.append((pa, None, s, s2, ev, dn))
        s, d = s2, dn
    return staged_debate(name, loadout, steps, d0, s0, seed, entry, py)


# coverage items no debate can reach, with the reason (docs/debate-engine-v2.md §10.10)
STAGED_UNREACHABLE = {
    "his zero inside a stage": "his credibility cannot reach 0 in the 6 counted rounds before the final stage "
                               "(an exhaustive search over argue / cut sequences ends at 71.64 of 230 at best)",
}


def staged_coverage(debates) -> list[tuple[str, int]]:
    """Per item: how many debates (ref side) reached it (docs/debate-engine-v2.md §10.10)."""
    a = load_chapter("d01s").acts
    items = {k: 0 for k in (
        "noted claim", "recall", "blocked: notebook full", "blocked: stage past", "stage won by thesis",
        "stage won by links", "stage held", "break row all (1 link)", "break row some (3 links)",
        "break row none (final reached, 0 won)", "keystone break by dismantle", "keystone break by cut",
        "reverse break", "time limit won", "time limit lost", "L1' played", "L2' played", "L5' played",
        "F3 removed by not_after_claims", "his zero inside a stage", "her zero inside a stage", "entry won",
        "entry lost")}
    for d in debates:
        hit = set()
        hit.add("entry won" if d.entry == "won" else "entry lost")
        for pa, oa, before, after, ev, dec in d.steps:
            for e in ev:
                k = e["kind"]
                if k == "claim_noted":
                    hit.add("noted claim")
                elif k == "recall_land":
                    hit.add("recall")
                elif k == "claim_blocked":
                    hit.add("blocked: notebook full" if e["reason"] == "notebook_full" else "blocked: stage past")
                elif k == "stage_end":
                    hit.add({"won_thesis": "stage won by thesis", "won_links": "stage won by links",
                             "held": "stage held"}[e["result"]])
                elif k == "ronpa" and e["via"] == "chain":
                    hit.add("break row all (1 link)" if before.stages_won >= a.n else "break row some (3 links)")
                elif k == "keystone_break":
                    hit.add(f"keystone break by {'dismantle' if e['via'] == 'dismantle' else 'cut'}")
                elif k == "reverse_ronpa":
                    hit.add("reverse break")
                elif k == "round_limit":
                    hit.add("time limit won" if after.outcome == "win" else "time limit lost")
                elif k == "opp_attach" and e["card"] in ("L1'", "L2'", "L5'"):
                    hit.add(f"{e['card']} played")
                elif k == "card_dropped" and e["reason"] == "not_after" and e["card"] == "F3":
                    hit.add("F3 removed by not_after_claims")
                elif k == "endgame" and e["trigger"] == "zero" and not before.in_final():
                    hit.add("his zero inside a stage")
                elif k == "debate_over" and e["reason"] == "zero" and not before.in_final():
                    hit.add("her zero inside a stage")
            if after.in_final() and after.stages_won == 0:
                hit.add("break row none (final reached, 0 won)")
        for h in hit:
            items[h] += 1
    return list(items.items())


# --------------------------------------------------------------------------------------------- harness

H_COLS = ["op", "kind", "claim", "target", "guard", "oppAct", "oppCard", "carry", "appr", "notes", "warmup", "seed",
          "entry", "ecard"]
H_NUM = ("guard", "seed")


def snap_lists() -> list:
    return G.ENGINE_LISTS


def snap_maps() -> list:
    out = [f"{G.PX}State", f"{G.PX}ClaimSoph", f"{G.PX}ClaimCrack", f"{G.PX}ClaimStand"]
    return out + ([f"{G.PX}EntryState"] if G.STAGED else [])


def snap_smaps() -> list:
    """string maps (snapshotted into hStr as <row>:%<map>:<key>)"""
    return [f"{G.PX}ClaimSource"] if G.STAGED else []


def harness_rows(debates) -> tuple[list[dict], list[tuple]]:
    # row 0 is idle: a compare's pulse does not fire on the very first evaluation (tick 0)
    blank = {c: (0 if c in H_NUM else "") for c in H_COLS}
    rows, index = [dict(blank)], []
    for d in debates:
        lo = d.loadout
        if getattr(d, "entry_steps", None) is not None:  # staged: §16.10 進入事態 before the debate
            rows.append({**blank, "op": "estart", "warmup": lo.warmup, "seed": d.seed})
            index.append((d, ("e", -1), len(rows) - 1))
            for j, card in enumerate(d.entry_picks):
                rows.append({**blank, "op": "eanswer", "ecard": card, "warmup": lo.warmup, "seed": d.seed})
                index.append((d, ("e", j), len(rows) - 1))
        rows.append({"op": "start", "kind": "", "claim": "", "target": "", "guard": 0, "oppAct": "", "oppCard": "",
                     "carry": ",".join(lo.carried), "appr": ",".join(lo.appraisals), "notes": ",".join(lo.notes),
                     "warmup": lo.warmup, "seed": d.seed, "entry": getattr(d, "entry", None) or "", "ecard": ""})
        index.append((d, -1, len(rows) - 1))
        for i, (pa, oa, *_r) in enumerate(d.steps):
            rows.append({"op": "round", "kind": pa.kind.value, "claim": pa.claim or "", "target": pa.target or "",
                         "guard": int(pa.guard), "oppAct": oa.kind.value if oa else "",
                         "oppCard": (oa.card or "") if oa else "", "carry": "", "appr": "", "notes": "",
                         "warmup": lo.warmup, "seed": d.seed, "entry": "", "ecard": ""})
            index.append((d, i, len(rows) - 1))
    return rows, index


def driver() -> str:
    """Row k of hIn: values written from tick 4k (loadout lists at 4k), pulse at 4k+1, snapshot at 4k+3."""
    T.reset()
    em = Emitter("h")
    n = em.node
    n("clock", "clock")
    n("tick", "atrium.expr", expr="round(sec * 60)")
    em.edge("clock.seconds", "tick.sec")
    n("row", "atrium.expr", expr="floor(t / 4)")
    em.edge("tick.value", "row.t")
    n("ph", "atrium.expr", expr="t - floor(t / 4) * 4")
    em.edge("tick.value", "ph.t")
    for c in H_COLS:
        n(f"c_{c}", "atrium.table.get", table="hIn", column=c, type="number" if c in H_NUM else "string")
        em.edge("row.value", f"c_{c}.row")
    for sig, c in ((f"{G.PX}CmdKind", "kind"), (f"{G.PX}CmdClaim", "claim"), (f"{G.PX}CmdTarget", "target"),
                   (f"{G.PX}CmdGuard", "guard"), (f"{G.PX}OppAct", "oppAct"), (f"{G.PX}OppCard", "oppCard"),
                   (f"{G.PX}Warmup", "warmup"), (f"{G.PX}Seed", "seed")) + (
                      ((f"{G.PX}Entry", "entry"), (f"{G.PX}EntryCard", "ecard")) if G.STAGED else ()):
        em.edge(f"c_{c}.value", f"world.{sig}")
    for op in ("start", "round") + (("estart", "eanswer") if G.STAGED else ()):
        n(f"is_{op}", "compare", op="eq")
        em.edge("c_op.value", f"is_{op}.a")
        em.edge(em.const(op), f"is_{op}.b")
        n(f"n_{op}", "select")
        em.edge(f"is_{op}.out", f"n_{op}.cond")
        em.edge(em.const(1), f"n_{op}.a")
        em.edge(em.const(0), f"n_{op}.b")

    def phase(k):
        nid = f"ph{k}"
        n(nid, "compare", op="eq")
        em.edge("ph.value", f"{nid}.a")
        em.edge(em.const(k), f"{nid}.b")
        return f"{nid}.true"

    def gate(nid, cond_port, src):
        n(nid, "atrium.gate")
        em.edge(cond_port, f"{nid}.cond")
        em.edge(src, f"{nid}.trigger")
        return f"{nid}.pass"

    p0 = gate("g0", "n_start.out", phase(0))
    for coll, c in ((f"{G.PX}Carry", "carry"), (f"{G.PX}Appraised", "appr"), (f"{G.PX}Notes", "notes")):
        n(f"clr_{coll}", "atrium.coll.clear", name=coll)
        n(f"add_{coll}", "atrium.coll.addAll", name=coll)
        em.edge(f"c_{c}.value", f"add_{coll}.text")
        em.edge(p0, f"clr_{coll}.trigger")
        em.edge(p0, f"add_{coll}.trigger")
    ph1 = phase(1)
    n("mStart", "merge")
    em.edge(gate("g1", "n_start.out", ph1), "mStart.in")
    em.edge("mStart.out", f"world.{G.PX}Start")
    n("mLock", "merge")
    em.edge(gate("g2", "n_round.out", ph1), "mLock.in")
    em.edge("mLock.out", f"world.{G.PX}Lock")
    if G.STAGED:
        for op, sig in (("estart", "EntryStart"), ("eanswer", "EntryAnswer")):
            n(f"m_{op}", "merge")
            em.edge(gate(f"g_{op}", f"n_{op}.out", ph1), f"m_{op}.in")
            em.edge(f"m_{op}.out", f"world.{G.PX}{sig}")
    ph3 = phase(3)
    for i, mp in enumerate(snap_smaps()):
        n(f"xf{i}", "atrium.map.forEach", name=mp)
        n(f"xk{i}", "format", format="{a}:%" + mp + ":{b}")
        em.edge("row.value", f"xk{i}.a")
        em.edge(f"xf{i}.key", f"xk{i}.b")
        n(f"xs{i}", "atrium.map.set", name="hStr")
        em.edge(f"xk{i}.out", f"xs{i}.key")
        em.edge(f"xf{i}.value", f"xs{i}.value")
        em.edge(f"xf{i}.each", f"xs{i}.trigger")
        em.edge(ph3, f"xf{i}.trigger")
    for i, mp in enumerate(snap_maps()):
        n(f"mf{i}", "atrium.map.forEach", name=mp)
        n(f"mk{i}", "format", format="{a}:" + mp + ":{b}")
        em.edge("row.value", f"mk{i}.a")
        em.edge(f"mf{i}.key", f"mk{i}.b")
        n(f"ms{i}", "atrium.map.set", name="hNum")
        em.edge(f"mk{i}.out", f"ms{i}.key")
        em.edge(f"mf{i}.value", f"ms{i}.value")
        em.edge(f"mf{i}.each", f"ms{i}.trigger")
        em.edge(ph3, f"mf{i}.trigger")
    for i, coll in enumerate(snap_lists()):
        n(f"lf{i}", "atrium.coll.forEach", name=coll)
        n(f"lk{i}", "format", format="{a}#" + coll + "#{b}")
        em.edge("row.value", f"lk{i}.a")
        em.edge(f"lf{i}.item", f"lk{i}.b")
        n(f"la{i}", "atrium.coll.add", name="hList")
        em.edge(f"lk{i}.out", f"la{i}.value")
        em.edge(f"lf{i}.each", f"la{i}.trigger")
        em.edge(ph3, f"lf{i}.trigger")
    for i, sig in enumerate(G.OUT_STR):
        n(f"sk{i}", "format", format="{a}:" + sig)
        em.edge("row.value", f"sk{i}.a")
        n(f"ss{i}", "atrium.map.set", name="hStr")
        em.edge(f"sk{i}.out", f"ss{i}.key")
        em.edge(f"world.{sig}", f"ss{i}.value")
        em.edge(ph3, f"ss{i}.trigger")
    for i, sig in enumerate(G.OUT_NUM):
        n(f"nk{i}", "format", format="{a}:@" + sig)
        em.edge("row.value", f"nk{i}.a")
        n(f"ns{i}", "atrium.map.set", name="hNum")
        em.edge(f"nk{i}.out", f"ns{i}.key")
        em.edge(f"world.{sig}", f"ns{i}.value")
        em.edge(ph3, f"ns{i}.trigger")
    return em.text()


def write_harness(out: Path, rows: list[dict], driver_text: str) -> int:
    (out / "flows").mkdir(parents=True)
    (out / "data").mkdir()
    shutil.copyfile(G.FLOW, out / "flows" / G.FLOW.name)
    (out / "flows" / "driver.xtflow").write_text(driver_text, encoding="utf-8", newline="\n")
    tables = {}
    for name, rel in G.TABLES.items():
        shutil.copyfile(ROOT / rel, out / "data" / f"{name}.json")
        tables[name] = f"data/{name}.json"
    (out / "data" / "hIn.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    tables["hIn"] = "data/hIn.json"
    game = {
        "game": 1, "xtatrium": "0.4", "name": "sherefox-d01-debate-harness",
        "stepSeconds": 0.016666666666666666, "gravity": [0, 0], "collisionCategories": [],
        "signals": G.SIGNALS, "input": {"actions": {}, "axes": []},
        "flows": ["flows/driver.xtflow", f"flows/{G.FLOW.name}"],
        "tables": tables,
        "collections": {**G.COLLECTIONS,
                        "hNum": {"kind": "map", "type": "number", "capacity": 65536},
                        "hStr": {"kind": "map", "type": "string", "capacity": 65536},
                        "hList": {"kind": "list", "type": "string", "capacity": 65536}},
    }
    (out / "game.json").write_text(json.dumps(game, ensure_ascii=False, indent=1), encoding="utf-8")
    return H_PERIOD * (len(rows) + 1)


# --------------------------------------------------------------------------------------------- compare

def parse_dump(colls: dict) -> tuple[dict, dict]:
    """-> (maps[row][map] = {key: value}, lists[row][coll] = [items]) plus strings in maps[row]['@str']."""
    maps: dict = {}
    for e in colls["hNum"]["entries"]:
        row, rest = e["key"].split(":", 1)
        if rest.startswith("@"):
            maps.setdefault(int(row), {}).setdefault("@num", {})[rest[1:]] = e["value"]
            continue
        mp, key = rest.split(":", 1)
        maps.setdefault(int(row), {}).setdefault(mp, {})[key] = e["value"]
    for e in colls["hStr"]["entries"]:
        row, sig = e["key"].split(":", 1)
        if sig.startswith("%"):
            mp, key = sig[1:].split(":", 1)
            maps.setdefault(int(row), {}).setdefault(mp, {})[key] = e["value"]
            continue
        maps.setdefault(int(row), {}).setdefault("@str", {})[sig] = e["value"]
    lists: dict = {}
    for item in colls["hList"]["items"]:
        row, coll, val = item.split("#", 2)
        lists.setdefault(int(row), {}).setdefault(coll, []).append(val)
    return maps, lists


def first_diff(want: dict, got: dict) -> str | None:
    for k, v in want.items():
        if got.get(k) != v:
            return f"{k}: expected {v!r}, got {got.get(k)!r}"
    return None


def check_row(s, ev_before, events, dec, m: dict, lists: dict, strs: dict, nums: dict) -> str | None:
    st = m.get(f"{G.PX}State")
    if not st:
        return "no state snapshot"
    want, got = ref_view(s), engine_view(st)
    got["record"] = lists.get(f"{G.PX}Record", [])
    err = first_diff(want, got)
    if err:
        return "state " + err
    mirrors = {f"{G.PX}PChain": [n.claim for n in s.player_chain], f"{G.PX}OChain": [n.card for n in s.opp_chain],
               f"{G.PX}Hand": list(s.hand), f"{G.PX}Knocked": list(s.knocked)}
    for coll, v in mirrors.items():
        if lists.get(coll, []) != v:
            return f"list {coll}: expected {v!r}, got {lists.get(coll, [])!r}"
    if sorted(lists.get(f"{G.PX}Known", [])) != sorted(s.known):
        return f"list d1Known: expected {sorted(s.known)!r}, got {sorted(lists.get('d1Known', []))!r}"
    if events is not None:
        want_ev = ref_records(events, ev_before, s if s.staged else None)
        got_ev = lists.get(f"{G.PX}Events", [])
        if got_ev != want_ev:
            for k in range(max(len(got_ev), len(want_ev))):
                a = want_ev[k] if k < len(want_ev) else "<none>"
                b = got_ev[k] if k < len(got_ev) else "<none>"
                if a != b:
                    return f"event {k + 1}: expected {a!r}, got {b!r}"
    if not s.outcome:
        ids, flags = ref_claims(s)
        if lists.get(f"{G.PX}ClaimList", []) != ids:
            return f"claim list: expected {ids!r}, got {lists.get('d1ClaimList', [])!r}"
        vd = K.void_rows(s)     # E8: refuted claims the picker greys out
        if lists.get(f"{G.PX}ClaimVoid", []) != vd:
            return f"void claims: expected {vd!r}, got {lists.get('d1ClaimVoid', [])!r}"
        for cid, (soph, red, stand) in flags.items():
            g_ = (bool(m.get(f"{G.PX}ClaimSoph", {}).get(cid)), bool(m.get(f"{G.PX}ClaimCrack", {}).get(cid)),
                  bool(m.get(f"{G.PX}ClaimStand", {}).get(cid)))
            if g_ != (soph, red, stand):
                return f"claim view {cid}: expected soph/crack/standing {(soph, red, stand)}, got {g_}"
        wd, gd = ref_decision(dec), engine_decision(st)
        err = first_diff(wd, gd)
        if err:
            return "decision " + err
        if strs.get(f"{G.PX}TellAction") != wd["action"]:
            return f"output d1TellAction: expected {wd['action']!r}, got {strs.get('d1TellAction')!r}"
        if strs.get(f"{G.PX}TellCard") != (wd["tell_card"] or ""):
            return f"output d1TellCard: expected {wd['tell_card']!r}, got {strs.get('d1TellCard')!r}"
        if s.staged:
            err = check_stage_lists(s, m, lists)
            if err:
                return err
    else:
        err = first_diff(ref_result(s), engine_result(st, lists))
        if err:
            return "result " + err
        if strs.get(f"{G.PX}Outcome") != s.outcome or nums.get(f"{G.PX}Grade") != s.grade:
            return "outputs d1Outcome / d1Grade"
        if nums.get(f"{G.PX}Privates") != s.privates:
            return "output d1Privates"
        fav = dict(RS.compute(s).favour)
        for w in G.FAV_WHO:
            if nums.get(G.fav_signal(w)) != fav.get(w, 0):
                return f"output {G.fav_signal(w)}: expected {fav.get(w, 0)}, got {nums.get(G.fav_signal(w))}"
    if nums.get(f"{G.PX}PlayerHp") != s.player_hp or nums.get(f"{G.PX}Round") != s.round:
        return "outputs d1PlayerHp / d1Round"
    if s.staged:
        return check_stage_outputs(s, strs, nums)
    return None


def table_bag(s) -> tuple[list, list]:
    """The §16.3 table and bag for the coming round, as docs/debate-engine-v2.md §10 defines them from ref:
    everything is on the table in the final stage and in endgame / §7.5 rounds (known.source_of)."""
    a = s.ch.acts
    open_all = s.endgame is not None or s.player_locked or s.in_final()
    table, bag = [], []
    for e, ed in s.ch.evidence.items():
        here = open_all or a.ev_stage.get(e, a.final) == s.stage
        if (ed.on_table or e in s.loadout.carried) and here:
            table.append(e)
        if e in s.loadout.carried and not ed.on_table and not here:
            bag.append(e)
    return table, bag


def check_stage_lists(s, m: dict, lists: dict) -> str | None:
    src = m.get(f"{G.PX}ClaimSource", {})
    for cid in G.CL:
        want = K.source_of(s, PlayerAction(PA.ARGUE, cid))
        if src.get(cid) != want:
            return f"claim source {cid}: expected {want!r}, got {src.get(cid)!r}"
    table, bag = table_bag(s)
    if lists.get(f"{G.PX}Table", []) != table:
        return f"list {G.PX}Table: expected {table!r}, got {lists.get(f'{G.PX}Table', [])!r}"
    if lists.get(f"{G.PX}Bag", []) != bag:
        return f"list {G.PX}Bag: expected {bag!r}, got {lists.get(f'{G.PX}Bag', [])!r}"
    return None


def check_stage_outputs(s, strs: dict, nums: dict) -> str | None:
    a = s.ch.acts
    need = a.break_need.get(s.stages_won)
    want_n = {"Stage": s.stage, "StageFinal": int(s.in_final()), "StageCount": a.final,
              "StageRound": s.stage_round + 1, "StageLimit": s.stage_limit, "StagesWon": s.stages_won,
              "Links": s.links_from(s.stage), "LinksFinal": s.links_from(a.final),
              "NotedStage": K.claim_stage(s.ch, s.note) if s.note else 0, "BreakNeed": need or 0}
    want_s = {"StageIssue": a.order[s.stage - 1], "Thesis": a.thesis(s.stage) or "",
              "ThesisStatus": ["unsaid", "on_chain", "down", "back_in_hand"][s.thesis[s.stage - 1]],
              "Noted": s.note or "",
              "BreakRow": "none" if s.stages_won == 0 else "all" if s.stages_won >= a.n else "some"}
    want_s |= {f"StageResult{i}": G.RESULTS[r] for i, r in enumerate(s.stage_result, 1)}
    want_s |= {f"StageNoted{i}": c or "" for i, c in enumerate(s.stage_noted, 1)}
    for k, v in want_n.items():
        if nums.get(G.PX + k) != v:
            return f"output {G.PX}{k}: expected {v!r}, got {nums.get(G.PX + k)!r}"
    for k, v in want_s.items():
        if strs.get(G.PX + k) != v:
            return f"output {G.PX}{k}: expected {v!r}, got {strs.get(G.PX + k)!r}"
    return None


def check_entry_row(d, j: int, m: dict, lists: dict, strs: dict, nums: dict) -> str | None:
    """After the entry start (j = -1) or the j-th answer: ref entry.EntryState and its events."""
    es, events = d.entry_steps[j + 1]
    got = m.get(f"{G.PX}EntryState", {})
    want = {"on": 1, "ri": es.reason, "wr": es.wrong, "res": {None: 0, "won": 1, "lost": 2}[es.result]}
    err = first_diff(want, got)
    if err:
        return "entry state " + err
    want_ev = [staged_record(e) for e in events]
    if lists.get(f"{G.PX}Events", []) != want_ev:
        return f"entry events: expected {want_ev!r}, got {lists.get(f'{G.PX}Events', [])!r}"
    ent = G.ENTRY
    reason = ent.reasons[es.reason][0] if es.result is None else 0
    first = ent.first_limit_on_fail if es.result == "lost" else G.ACTS.limits[0]
    outs = {"EntryReason": reason, "EntryWrong": es.wrong, "EntryLimit": ent.fail_at, "EntryFirstLimit": first}
    for k, v in outs.items():
        if nums.get(G.PX + k) != v:
            return f"output {G.PX}{k}: expected {v!r}, got {nums.get(G.PX + k)!r}"
    if strs.get(f"{G.PX}EntryResult") != (es.result or ""):
        return f"output {G.PX}EntryResult: expected {es.result!r}, got {strs.get(f'{G.PX}EntryResult')!r}"
    return None


def compare(debate: Debate, index, maps, lists) -> tuple[int, str | None]:
    rows = [(i, r) for d, i, r in index if d is debate]
    for i, row in rows:
        m, li = maps.get(row, {}), lists.get(row, {})
        strs, nums = m.get("@str", {}), m.get("@num", {})
        if isinstance(i, tuple):
            err = check_entry_row(debate, i[1], m, li, strs, nums)
            if err:
                return 0, f"entry step {i[1] + 1}: {err}"
            continue
        if i < 0:
            start_ev = getattr(debate, "start_events", None)
            err = check_row(debate.start_state, debate.start_state, start_ev, debate.start_decision, m, li, strs,
                            nums)
            if err:
                return 0, err
            continue
        pa, oa, before, after, ev, dec = debate.steps[i]
        err = check_row(after, before, ev, dec, m, li, strs, nums)
        if err:
            if VERBOSE:
                nl = chr(10)
                err += (nl + "      expected events " + json.dumps(ref_records(ev, before, after if after.staged
                                                                                      else None), ensure_ascii=False)
                        + nl + "      engine events   " + json.dumps(li.get(f"{G.PX}Events", []), ensure_ascii=False))
            return i + 1, err
    return len(debate.steps), None


# --------------------------------------------------------------------------------------------- main

def main(argv: list[str]) -> int:
    seeds = int(argv[argv.index("--seeds") + 1]) if "--seeds" in argv else 4
    global VERBOSE
    verbose = VERBOSE = "--verbose" in argv
    keep = Path(argv[argv.index("--keep") + 1]) if "--keep" in argv else None
    variant = argv[argv.index("--variant") + 1] if "--variant" in argv else "d01"
    if variant not in G.VARIANTS:
        raise SystemExit(f"unknown variant {variant!r} (known: {', '.join(G.VARIANTS)})")
    G.setup(variant)
    staged = G.STAGED
    names = [argv[i + 1] for i, a in enumerate(argv) if a == "--route"] or list(RA.ROUTES if staged else RT.ROUTES)
    t0 = time.perf_counter()
    for path, text in G.generated().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    n_nodes, n_edges = G.graph_stats()
    drv = driver()
    jobs = []  # (label, seed, debates)
    if staged:
        # one harness run per route: a staged snapshot is about 600 map entries per row (hNum holds 65536)
        for d in staged_route_debates(names) + ([] if "--route" in argv else staged_scripted_debates()):
            jobs.append((d.name, d.seed, [d]))
    else:
        jobs.append(("routes", 1, route_debates(names)))
    if "--no-play" not in argv and staged:
        for seed in range(1, seeds + 1):
            for lname, lo in STAGED_CARRY.items():
                for entry in ("won", "lost"):
                    label = f"play seed {seed} loadout {lname} entry {entry}"
                    jobs.append((label, seed, [staged_play_debate(label, lo, seed, entry)]))
                    label = f"fuzz seed {seed} loadout {lname} entry {entry}"
                    jobs.append((label, seed, [staged_fuzz_debate(label, lo, seed, entry)]))
    elif "--no-play" not in argv:
        for seed in range(1, seeds + 1):
            for lname, lo in loadouts().items():
                label = f"play seed {seed} loadout {lname}"
                jobs.append((label, seed, [play_debate(label, lo, seed)]))
                label = f"fuzz seed {seed} loadout {lname}"
                jobs.append((label, seed, [fuzz_debate(label, lo, seed)]))
    t_ref = time.perf_counter() - t0
    env = dict(os.environ, XTATRIUM_XTFRAME_DIR=XTFRAME)
    failed = 0
    with tempfile.TemporaryDirectory(prefix="sherefox-d01-") as tmp:
        t1 = time.perf_counter()

        def run_job(k):
            label, seed, debates = jobs[k]
            hdir = Path(tmp) / f"h{k}"
            rows, index = harness_rows(debates)
            ticks = write_harness(hdir, rows, drv)
            dump = Path(tmp) / f"dump{k}.json"
            p = subprocess.run([str(EXE), "run", "--game", str(hdir), "--ticks", str(ticks), "--seed", str(seed),
                                "--dump", str(dump)], capture_output=True, text=True, encoding="utf-8", env=env)
            out = []
            if p.returncode != 0 or not dump.exists():
                return label, f"harness run exit {p.returncode}: {p.stdout}{p.stderr}", out
            colls = json.loads(dump.read_text(encoding="utf-8"))["collections"]
            dump.unlink()
            if k != 0 or not keep:
                shutil.rmtree(hdir)
            maps, lists = parse_dump(colls)
            for d in debates:
                n, err = compare(d, index, maps, lists)
                out.append((d, n, err))
            return label, (f"stderr not empty: {p.stderr.strip()[:2000]}" if p.stderr.strip() else None), out

        results = []
        with ThreadPoolExecutor(max_workers=max(1, min(16, os.cpu_count() or 4))) as pool:
            for label, problem, out in pool.map(run_job, range(len(jobs))):
                if problem:
                    print(f"FAIL {label}: {problem}")
                    failed += 1
                results += out
        t_run = time.perf_counter() - t1
        if keep:
            if keep.exists():
                shutil.rmtree(keep)
            shutil.copytree(Path(tmp) / "h0", keep)
    print(f"engine: {n_nodes} nodes / {n_edges} edges; {len(jobs)} harness runs; ref + generate {t_ref:.1f} s, "
          f"compile + run {t_run:.1f} s")
    for d, n, err in results:
        tag = ""
        if d.name.startswith("route "):
            name = d.name.split()[1]
            rp = (RA if staged else RT).replay(name)
            bad = [i for i, p_ in enumerate(rp.producible) if p_ is False]
            tag = f"; ref policy cannot produce rounds {bad}" if bad else ""
        if err:
            failed += 1
            where = "start" if n == 0 else f"round {n}"
            print(f"FAIL {d.name} ({len(d.steps)} rounds{tag}): {where}: {err}")
            if verbose:
                pa, oa, before, after, ev, dec = d.steps[max(0, n - 1)] if d.steps else (None,) * 6
                print("      ref events: " + json.dumps(ev, ensure_ascii=False, default=str)[:3000])
        else:
            res = d.steps[-1][3].outcome if d.steps else None
            print(f"PASS {d.name} ({len(d.steps)} rounds, {res or 'unfinished'}{tag})")
    total = len(results)
    print(f"{total - sum(1 for _, _, e in results if e)}/{total} debates pass")
    # v2 demo 4.4: every ending line (ch §2 S08-S10) must be reached by at least one engine-checked debate (the
    # default four seeds and the routes do; a narrower run only reports it)
    seen = set()
    for d, n, err in results:
        s = d.steps[-1][3] if d.steps else None
        if s is not None and s.outcome and not err:
            e = EP.epilogue(s)
            seen.update(e.s08 + e.s09 + e.s10)
    every = [f"SCR_D01_S08_L{i:03d}" for i in range(1, 13)] + [f"SCR_D01_S09_L{i:03d}" for i in range(1, 9)]         + [f"SCR_D01_S10_L{i:03d}" for i in range(1, 10)]
    missing = [x for x in every if x not in seen]
    full_run = "--route" not in argv and "--no-play" not in argv and seeds >= 4
    print(f"ending lines reached: {len(every) - len(missing)}/{len(every)}"
          + (f" (missing {', '.join(missing)})" if missing else ""))
    if staged:
        cov = staged_coverage([d for d, _, _ in results])
        print("coverage (debates reaching each item):")
        for item, n in cov:
            print(f"  {n:4d}  {item}")
        for item, why in STAGED_UNREACHABLE.items():
            print(f"  unreachable: {item}: {why}")
        zero = [item for item, n in cov if n == 0 and item not in STAGED_UNREACHABLE]
        if zero and full_run:
            print("FAIL coverage: " + ", ".join(zero))
            failed += 1
        return 1 if failed else 0
    if missing and full_run:
        print("FAIL ending coverage")
        failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
