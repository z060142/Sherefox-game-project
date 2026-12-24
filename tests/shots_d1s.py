# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Review screenshots of the staged debate screen (docs/flows.md §4.16) from the check's recordings
(tests/gen_d1s_play.py), zh-TW and English, wgpu with msaa 4: the moments are found in each recording's port trace.

Usage (from the project root):
    uv run tests/shots_d1s.py OUT_DIR [--claims]

--claims: the claim-level scenes instead (docs/debate-drama-v2.md §5.1): a land, a cut and the dismantle scene, an
earlier stage's scene kept for the final stage, an excuse coming back (act1_03A_callback), the recall with its land
scene, the do:break scene's end (the Break), the time limit's ending with whole-number credibility, a noted claim's
choosing screen without a damage preview, the three stage title cards, a wrong entry pick in the system caption.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
import check_d1s_play as C  # noqa: E402
import gen_d1s_play as G  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import EXE, XTFRAME  # noqa: E402

P = C.P


def first(at, lo: int, pred, hi: int = 10 ** 9) -> int | None:
    for t, p, v, c in at.tr.ticks:
        if lo <= t < hi and pred(p, c):
            return t
    return None


def plan(ticks: dict) -> list[tuple[str, str, int]]:
    """(shot name, route, tick)."""
    out = []
    zh = C.S["zh-TW"]

    def tr(route):
        name = f"d1s_route{route}"
        at, _ = C.run(name, f"tests/d1splay_harness{route}", ticks[name], "zh-TW")
        return at, ticks[name + "_marks"]
    at, m = tr("1")
    out.append(("01_entry_cards", "1", m["picks"][0] - 5))
    t = first(at, m["begin"], lambda p, c: "cutin.card_seq" in c)
    out.append(("03_method_open_card", "1", t + 45))
    out.append(("04_choosing_stage1", "1", m["chosen1"]))
    fin = next(n for n, (s, _, _) in enumerate(G.forced("1"), start=1) if s.in_final())
    out.append(("09_choosing_final", "1", m[f"chosen{fin}"]))
    t = first(at, m["begin"], lambda p, c: p.get("cutin.big") == "CUT_RONPA" and "cutin.big_seq" in c)
    out.append(("11_break", "1", t + 25))
    out.append(("12_result", "1", m["result"] + 5))
    # a wrong pick: the first route whose entry has one (the count turns to 1)
    for route in G.ROUTES:
        if any(c != r for c, r in zip(ticks[f"d1s_route{route}_entry"], ("ENT1", "ENT2", "ENT3"))):
            at, m = tr(route)
            t = first(at, m["begin"], lambda p, c: P("ent_wrong_text") in c and "1" in p[P("ent_wrong_text")][:5])
            out.append(("02_entry_wrong", route, t + 30))
            break
    # an amber warning on a bag claim (route 1's first probe that would be noted)
    at, m = tr("1")
    n = next(n for n in range(1, 20) if f"warnB{n}" in m and at.get(m[f"warnB{n}"], P("warn_kind")) == 1.0)
    out.append(("05_bag_warning_amber", "1", m[f"warnB{n}"] + 2))
    # route 3: a noted round's playback (the Inspector stops her), the stage result, stage 2's opening and the recall
    at, m = tr("3")
    held = next(n for n, (s, pa, _) in enumerate(G.forced("3"), start=1)
                if pa.claim and C.K.source_of(s, pa) == "noted")
    t = first(at, m[f"lock{held}"] + 1, lambda p, c: P("line_seq") in c and p.get(P("speech_who")) == zh["SPK_INSPECTOR_BASKERVILLE"])
    out.append(("06_noted_playback", "3", t + 20))
    res = first(at, m["begin"], lambda p, c: P("sys_line") in c and p[P("sys_line")].startswith(zh["UI_V2_SEG_RESULT_WIN_CUT"][:4]))
    prev = max(tt for tt, k, _ in C.ui_events(at, m["begin"], res) if k == "text")
    out.append(("07a_stage_result_scene", "3", prev + 20))
    out.append(("07b_stage_result_line", "3", res + 20))
    rec = first(at, res, lambda p, c: P("line_seq") in c and zh["SCN_D01S_recall_1"].split("{")[0] in p.get(P("speech"), ""))
    card = first(at, res, lambda p, c: "cutin.card_seq" in c)
    out.append(("08a_stage2_card", "3", card + 45))
    out.append(("08b_recall", "3", rec + 20))
    # a refused pick (red warning): the first chosen moment with warn_kind 2
    for route in G.ROUTES:
        at, m = tr(route)
        n = next((n for n in range(1, 20) if f"chosen{n}" in m and at.get(m[f"chosen{n}"], P("warn_kind")) == 2.0), None)
        if n:
            out.append(("10_refused_warning_red", route, m[f"chosen{n}"]))
            break
    # the time limit's ending (route 6: the player ahead)
    at, m = tr("6")
    t = first(at, m[f"lock{len(G.forced('6'))}"], lambda p, c: P("line_seq") in c and
              p.get(P("speech")) == zh[C.sk("timeout_win:1")])
    out.append(("13_time_limit", "6", t + 20))
    return out


def step_tick(at, m: dict, route: str, rn: int, pred) -> int | None:
    """The tick at which the first shown oracle step of round `rn` (0 = the opening) matching `pred` appears: the
    check's step list and the screen's text / card events align one to one (check_d1s_play check_steps)."""
    from sherefox_ref.v2.resolve import debate_start_events
    rounds = G.forced(route)
    d = C.LN.staged_debate_steps(G.CH, G.route_picks(route), debate_start_events(rounds[0][0]), rounds,
                                 [None] * len(rounds))
    if rn == 0:
        want, lo, hi = d["opening"], m["begin"], m["lock1"]
    else:
        want, lo, hi = d["rounds"][rn - 1]["steps"], m[f"lock{rn}"], m.get(f"lock{rn + 1}", m["end"])
    want = [st for st in want if G.shown(st)]
    got = C.ui_events(at, lo, hi)
    for st, g in zip(want, got):
        if pred(st):
            return g[0]
    return None


def claims_plan(ticks: dict) -> list[tuple[str, str, int]]:
    """(shot name, route, tick) of the claim-level scenes and this task's fixes (--claims)."""
    out = []
    cache: dict = {}

    def tr(route):
        if route not in cache:
            name = f"d1s_route{route}"
            cache[route] = (C.run(name, f"tests/d1splay_harness{route}", ticks[name], "zh-TW")[0],
                            ticks[name + "_marks"])
        return cache[route]

    def scene_row(name, route, rn, scene, row=1, delay=25):
        at, m = tr(route)
        t = step_tick(at, m, route, rn, lambda st: st.kind == "scene" and st.scene == scene and st.row >= row)
        if t is None:
            raise SystemExit(f"{name}: {scene} row {row} not in route {route} round {rn}")
        out.append((name, route, t + delay))
    scene_row("01_land_method_land_01A", "5", 7, "method_land_01A", 2)
    scene_row("02_cut_method_cut_01A", "1", 2, "method_cut_01A", 4)
    scene_row("03_dismantle_act3_L2", "2", 7, "act3_dismantle_L2", 4)
    scene_row("04_kept_scene_in_final_act1_04A", "3", 10, "act1_04A", 2)
    scene_row("05_excuse_back_act1_03A_callback", "c1", 13, "act1_03A_callback", 1)
    scene_row("06a_recall", "3", 2, "recall", 1)
    scene_row("06b_recall_land_act1_land_11_row2", "3", 2, "act1_land_11", 2)
    at, m = tr("2")
    t = first(at, m["lock7"], lambda p, c: p.get("cutin.big") == "CUT_RONPA" and "cutin.big_seq" in c)
    out.append(("07_do_break_ronpa", "2", t + 25))
    scene_row("07b_do_break_scene_end", "2", 7, "act3_dismantle_L2", 13, 10)
    at, m = tr("6")
    t = step_tick(at, m, "6", len(G.forced("6")), lambda st: st.kind == "scene" and st.scene == "timeout_win"
                  and st.row == 2)
    out.append(("08_time_limit_whole_numbers", "6", t + 25))
    # a noted claim selected: the amber warning and no damage preview (route 1's first bag probe that would be noted)
    at, m = tr("1")
    n = next(n for n in range(1, 20) if f"warnB{n}" in m and at.get(m[f"warnB{n}"], P("warn_kind")) == 1.0)
    out.append(("09_noted_claim_no_preview", "1", m[f"warnB{n}"] + 2))
    for i, (route, rn, sc) in enumerate((("1", 0, "method_open"), ("3", 2, "act1_open"), ("3", None, "final_open")), 1):
        at, m = tr(route)
        if rn is None:      # the round whose playback opens that stage
            from sherefox_ref.v2.resolve import debate_start_events
            rounds = G.forced(route)
            d = C.LN.staged_debate_steps(G.CH, G.route_picks(route), debate_start_events(rounds[0][0]), rounds,
                                         [None] * len(rounds))
            rn = next(j for j, rd in enumerate(d["rounds"], 1) if any(st.scene == sc for st in rd["steps"]))
        t = step_tick(at, m, route, rn, lambda st, sc=sc: st.kind == "scene" and st.scene == sc and st.row == 1)
        if t is None:
            raise SystemExit(f"title card {sc} not in route {route} round {rn}")
        out.append((f"10{'abc'[i - 1]}_title_card_{sc}", route, t + 45))
    # a wrong entry pick: the card's text in the system caption
    for route in G.ROUTES:
        at, m = tr(route)
        t = step_tick(at, m, route, 0, lambda st: st.kind == "pick" and st.sys)
        if t is not None:
            out.append(("11_entry_wrong_pick_caption", route, t + 20))
            break
    return out


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    tw = TempWatch().__enter__()
    try:
        subprocess.run([sys.executable, str(TESTS / "gen_d1s_play.py")], check=True, cwd=ROOT)
        ticks = json.loads((TESTS / "d1s_ticks.json").read_text(encoding="utf-8"))
        shots = claims_plan(ticks) if "--claims" in sys.argv else plan(ticks)
        by_route: dict[str, list[tuple[str, int]]] = {}
        for name, route, t in shots:
            by_route.setdefault(route, []).append((name, t))
        for route, items in by_route.items():
            for lang in ("zh-TW", "en"):
                tmp = Path(tempfile.mkdtemp(prefix="d1sshots-"))
                try:
                    at_ = ",".join(str(t) for t in sorted({t for _, t in items}))
                    p = subprocess.run([str(EXE), "shot", "--game", f"tests/d1splay_harness{route}", "--replay",
                                        str(TESTS / f"d1s_route{route}.atrec"), "--at", at_, "--out", str(tmp),
                                        "--lang", lang, "--renderer", "wgpu", "--msaa", "4"],
                                       capture_output=True, cwd=ROOT, env=dict(os.environ, XTATRIUM_XTFRAME_DIR=XTFRAME))
                    if p.returncode != 0:
                        raise SystemExit(f"shot route {route} failed: {p.stderr.decode('utf-8', 'replace')}")
                    for name, t in items:
                        shutil.copyfile(tmp / f"shot-{t:06d}.png", out / f"{name}_{'zh' if lang == 'zh-TW' else 'en'}.png")
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
        for name, route, t in shots:
            print(f"{name}: route {route}, tick {t}")
    finally:
        for route in G.ROUTES:
            shutil.rmtree(G.harness_dir(route), ignore_errors=True)
    tw.__exit__(None, None, None)
    if tw.leaks:
        print("FAIL temp: " + ", ".join(tw.leaks))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
