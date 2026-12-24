# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the recording of chapter 103, the whole new demo chapter (docs/flows.md §4.17, tests/README.md), and its
harness, for tests/check_d1s_chapter.py.

tests/d1s_chapter.atrec, one session from the title (harness tests/d1schap_harness):

1. Chapter 103 from the version row `staged`: the S01 paper, S02, S03, the bridge scene search_permit (a click per
   line), the investigation (every hotspot; the appraisals A01 and A04 in the evidence list, then a third one, E02,
   which must be refused; the notes page), the carry screen (Ask Arthur on arrival; the eight of ref routes_acts FULL;
   Ask Arthur twice with eight chosen; a ninth that does not fit; confirm, yes), the staged debate exactly as
   tests/gen_d1s_play.py plays it (its staged_play: route 1's entry picks, rounds and outro; the opponent pinned by
   the harness, route 1's loadout is what the investigation and carry hand over), the result overlay's button (繼續
   in the whole chapter), then S08, the result screen, S09, S10 and S11's back to title (tests/gen_d1_play.py
   epilogue, the ref epilogue of route 1's final state). Marks without a prefix.
2. Chapter 101 from the version row `old` (tests/gen_d1_full.py route A: the story with its warm-up, the
   investigation, the carry, the pinned debate, the ending, back to title). Marks `old_`.
3. Chapter 103 again: the story, the investigation (the evidence hotspots only; E01 appraised), the carry screen with
   SECOND (seven: fewer than 8; Ask Arthur with seven chosen), confirm, yes, and the staged debate's opening up to its
   first choosing screen (staged_play without rounds), then 議論 so the picker shows. Marks `again_`.

The harness is tests/gen_d1_play.py's for route A (101's opponent pinned by d1OppAct / d1OppCard) plus a flow
d1stest that pins the staged opponent by world.d1sRound to routes_acts route 1 (tests/gen_d1s_play.py's pins, without
its loadout swap: the carry step writes the loadout here). Ticks and marks in tests/d1s_chapter_ticks.json.

Usage (from the project root):
    uv run tests/gen_d1s_chapter.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
import gen_d1_full as gf  # noqa: E402
import gen_d1_m3 as gm  # noqa: E402
import gen_d1_play as gd  # noqa: E402
import gen_d1_story as gs  # noqa: E402
import gen_d1s_inv as GI  # noqa: E402
import gen_d1s_play as GS  # noqa: E402
from sherefox_ref.v2 import routes as RT  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2.model import Loadout  # noqa: E402
from sherefox_ref.v2.resolve import resolve_round  # noqa: E402

NAME = "d1s_chapter"
HARNESS = TESTS / "d1schap_harness"
GAME = "tests/d1schap_harness"
VERSION = "staged"                 # the version row of the whole chapter 103
OLD_ROUTE = "A"                    # chapter 101 in the middle (tests/gen_d1_full.py)
ROUTE = "1"                        # the staged debate: ref routes_acts route 1
LOADOUT = RA.ROUTES[ROUTE].loadout  # FULL, A01 + A04, every note
ENTRY = RA.ROUTES[ROUTE].entry
BRIDGE = "search_permit"
HOST = "E01"                       # the host's exhibit: not on the carry list
CARRY_LIMIT = 8
EXTRA = "E12"                      # the ninth that does not fit
THIRD = "E02"                      # the third appraisal (refused)
# the second run: seven of FULL (fewer than 8), E01 appraised only, the notes found on the evidence hotspots
SECOND_CARRY = tuple(e for e in RA.FULL if e != "E11")
SECOND_APPR = ("A01",)
APPR_EV = {"A01": "E01", "A02": "E02", "A04": "E04"}


class Rec(GS.Rec, GI.Rec):
    """The staged recorder (gen_d1s_play: steps, staged_round) with the D01 screens' helpers (see, mark, expect)."""


def carry_list() -> list[str]:
    """The carry screen's rows in chapter 103 when everything is found: data order without the host's exhibit."""
    return [e for e in gm.ITEMS if e != HOST]


def section(r: Rec, prefix: str, fn) -> None:
    """Run fn(r) with its own marks, which then get `prefix` (the marks from before keep their names and values)."""
    before = r.marks
    r.marks = {}
    fn(r)
    r.marks = {**before, **{prefix + k: v for k, v in r.marks.items()}}


def story(r: Rec) -> None:
    """From the title: the row `staged`, the S01 paper, S02, S03 and the bridge scene (a click per line); marks
    `paper`, `inv` (the investigation's first tick) and the shown lines (r.shown)."""
    gd.choose(r, VERSION, 40)
    r.marks["start"] = r.t
    r.t += 30
    r.see("paper", "D01_OPEN")
    r.marks["paper"] = r.t + 6
    r.click("paper", gs.PAPER, gs.WAIT)
    for scene in ("S02", "S03", BRIDGE):
        for lid in gs.scene_lines(scene):
            r.see("vn", lid)
            r.click("vn", gs.VN, gs.WAIT)
    r.t += 30
    r.marks["inv"] = r.t
    r.t += 30


def investigate(r: Rec, spots: list[dict], apprs, third: bool) -> None:
    """Every hotspot of `spots` in place order as chapter 103 shows it (tests/gen_d1s_inv.py Inv: the note's second
    step with her thought, the talks on the vn, the one-line notes after them and the waiting thoughts; docs/flows.md
    §4.18), then the evidence list: the appraisals `apprs` (a click on the remark shows her line), (third) a third one
    refused, the notes page."""
    inv = GI.Inv(r)
    for s in spots:
        inv.visit(s["id"])
    r.t += 20
    found = inv.found()
    r.click("d1inv", gm.BOOK_BTN, 10)
    r.mark("book", 20)
    r.t += 20
    for a in apprs:
        r.click("d1book", gm.card_xy(found.index(APPR_EV[a])), 12)
        r.click("d1book", gm.APPRAISE, 10)
        r.mark(f"appr_{a}", 10)
        r.t += 10
        r.click("d1book", GI.REMARK_XY, 10)     # her line after Arthur's (chapter 103)
        r.t += 10
    if third:     # a third appraisal: refused (fixed 2 in chapter 103)
        r.click("d1book", gm.card_xy(found.index(THIRD)), 12)
        r.mark("third_sel", 10)
        r.t += 10
        r.click("d1book", gm.APPRAISE, 10)
        r.mark("third", 10)
        r.t += 10
    r.click("d1book", gm.TAB_PN, 10)
    r.mark("notes_page", 20)
    r.t += 30
    r.click("d1book", gm.BOOK_X, 10)
    r.t += 10
    r.mark("inv_end", 2)


def carry(r: Rec, chosen, found: list[str], full: bool) -> None:
    """The carry screen: Ask Arthur on arrival, the chosen items, Ask Arthur twice (marks ask1, ask2), (full) a ninth
    that does not fit, confirm, yes; ends on the yes click (the debate step begins on the next tick)."""
    rows = [e for e in found if e != HOST]
    r.click("d1inv", gm.END_BTN, 10)
    r.mark("carry", 20)
    r.t += 20
    r.click("d1carry", gm.ASK, 10)
    r.mark("ask0", 6)
    r.t += 6
    for e in chosen:
        r.click("d1carry", gm.item_xy(rows.index(e)), 10)
    r.mark("chosen", 6)
    r.t += 6
    for k in (1, 2):
        r.click("d1carry", gm.ASK, 10)
        r.mark(f"ask{k}", 6)
        r.t += 6
    if full:
        r.click("d1carry", gm.item_xy(rows.index(EXTRA)), 10)
        r.mark("ninth", 6)
        r.t += 6
    r.click("d1carry", gm.CONFIRM, 10)
    r.mark("confirm", 10)
    r.t += 20


def debate(r: Rec, loadout, rounds: list) -> dict:
    """The staged debate as tests/gen_d1s_play.py plays it (staged_play), started by the carry screen's yes instead of
    the title's version row (its gd.choose is swapped for that click while it runs)."""
    def go(rec, version, wait):
        rec.click("d1carry", gm.YES, 10)
    keep = gd.choose
    gd.choose = go
    try:
        return GS.staged_play(r, loadout, ENTRY, GS.entry_picks(ENTRY, GS.ENTRY_SEED[ROUTE]), rounds)
    finally:
        gd.choose = keep


def chapter(r: Rec) -> None:
    story(r)
    investigate(r, gm.SPOTS, LOADOUT.appraisals, third=True)
    carry(r, LOADOUT.carried, gm.ITEMS, full=True)
    rounds = GS.forced(ROUTE)
    debate(r, LOADOUT, rounds)
    s, pa, oa = rounds[-1]
    gd.epilogue(r, resolve_round(s, pa, oa)[0])


def old_chapter(r: Rec) -> None:
    lo = RT.ROUTES[OLD_ROUTE].loadout
    gs.story(r, gs.RUNS[{"fail": "fail", "pass": "pass", "pass_clean": "clean"}[lo.warmup]])
    gf.investigate(r, OLD_ROUTE)
    gf.carry(r, OLD_ROUTE)
    gf.debate(r, OLD_ROUTE)


def second_spots() -> list[dict]:
    return [s for s in gm.SPOTS if s["ev"]]


def second_loadout() -> Loadout:
    """What the second run hands over: SECOND_CARRY, SECOND_APPR, the notes its hotspots gave (data order)."""
    from gen_inv_v2 import NOTES
    got = {s["note"] for s in second_spots()} | {s["pairNote"] for s in second_spots()
                                                 if any(p["id"] == s["pair"] for p in second_spots())}
    return Loadout(SECOND_CARRY, SECOND_APPR, tuple(n for n in NOTES if n in got))


def again(r: Rec) -> None:
    story(r)
    spots = second_spots()
    investigate(r, spots, SECOND_APPR, third=False)
    found = [i for i in gm.ITEMS if any(i in s["ev"].split(",") for s in spots)]
    carry(r, SECOND_CARRY, found, full=False)
    debate(r, second_loadout(), [])
    r.click("d1sdebate", GS.ACT_XY[1], 30)    # 議論: the picker shows the table and the bag (review screenshot)
    r.mark("argue", 30)
    r.t += 30


def build_harness() -> None:
    """tests/d1schap_harness: tests/gen_d1_play.py's harness of route A, plus the flow d1stest (before the staged
    engine) that writes routes_acts route 1's opponent move of the round (world.d1sRound) into d1sOppAct /
    d1sOppCard."""
    gd.build_harness(OLD_ROUTE, out=HARNESS)
    game = json.loads((HARNESS / "game.json").read_text(encoding="utf-8"))
    rows = [{"id": str(n), "act": oa.kind.value, "card": oa.card or ""}
            for n, (_, _, oa) in enumerate(GS.forced(ROUTE), start=1)]
    (HARNESS / "data" / "flow" / "d1stest.json").write_text(
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8", newline="\n")
    game["tables"]["d1stest"] = "data/flow/d1stest.json"
    nodes = [
        {"id": "rnd", "type": "toString", "params": {"decimals": 0}},
        {"id": "row", "type": "atrium.table.find", "params": {"table": "d1stest", "column": "id"}},
        {"id": "act", "type": "atrium.table.get", "params": {"table": "d1stest", "column": "act", "type": "string"}},
        {"id": "card", "type": "atrium.table.get", "params": {"table": "d1stest", "column": "card", "type": "string"}},
    ]
    edges = [
        {"from": "world.d1sRound", "to": "rnd.in"}, {"from": "rnd.out", "to": "row.value"},
        {"from": "row.row", "to": "act.row"}, {"from": "row.row", "to": "card.row"},
        {"from": "act.value", "to": "world.d1sOppAct"}, {"from": "card.value", "to": "world.d1sOppCard"},
    ]
    (HARNESS / "flows" / "d1stest.xtflow").write_text(json.dumps({"version": 1, "nodes": nodes, "edges": edges},
                                                                indent=1) + "\n", encoding="utf-8", newline="\n")
    flows = game["flows"]
    flows.insert(flows.index("flows/d01s_debate_engine.xtflow"), "flows/d1stest.xtflow")
    (HARNESS / "game.json").write_text(json.dumps(game, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                       newline="\n")


def remove_harness() -> None:
    shutil.rmtree(HARNESS, ignore_errors=True)


def record() -> dict:
    r = Rec(GAME)
    chapter(r)
    r.t += 30
    section(r, "old_", old_chapter)
    r.t += 30
    section(r, "again_", again)
    end = r.write(NAME, 60)
    return {"ticks": end, "marks": r.marks, "shown": r.shown}


def main() -> int:
    build_harness()
    out = record()
    (TESTS / f"{NAME}_ticks.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
