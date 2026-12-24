# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Review screenshots of the staged debate screen (docs/flows.md §4.16) from the check's recordings
(tests/gen_d1s_play.py), zh-TW and English, wgpu with msaa 4: the moments are found in each recording's port trace.

Usage (from the project root):
    uv run tests/shots_d1s.py OUT_DIR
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


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    tw = TempWatch().__enter__()
    try:
        subprocess.run([sys.executable, str(TESTS / "gen_d1s_play.py")], check=True, cwd=ROOT)
        ticks = json.loads((TESTS / "d1s_ticks.json").read_text(encoding="utf-8"))
        shots = plan(ticks)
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
