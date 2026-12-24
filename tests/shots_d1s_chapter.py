# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Review screenshots of chapter 103, the whole new demo chapter (docs/flows.md §4.17), from the check's recording
(tests/gen_d1s_chapter.py), zh-TW and English, wgpu with msaa 4: search_permit, the investigation with its two
appraisals, the evidence list after the third appraisal was refused, the notes page, the carry screen with
eight chosen (no E01) and the ninth refused, the staged debate's first choosing screen with the carried evidence, the
result overlay (繼續), S08, the result screen, S09, S10, S11, and the second run's carry screen (seven) and first
choosing screen.

Usage (from the project root):
    uv run tests/shots_d1s_chapter.py OUT_DIR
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
import check_d1_m3 as cm  # noqa: E402
import check_d1_play as cd  # noqa: E402
import check_playthrough as cp  # noqa: E402
import gen_d1s_chapter as G  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import EXE, XTFRAME  # noqa: E402


def first_choose(at, after: int) -> int:
    return next(t for t, p, v, _ in at.tr.ticks if t > after and "d1sdebate" in v
                and p.get("d1sdebate.phase") == 0.0 and at.get(t, "d1sdebate.ev_table"))


def plan(info: dict) -> list[tuple[str, int]]:
    m, shown = info["marks"], info["shown"]
    events, _ = cd.run(G.NAME, G.GAME, info["ticks"], "zh-TW")
    at = cm.At(cp.Trace(events), events)
    bridge = {lid: t for scr, lid, t in shown if lid.startswith("SCN_D01S_") and t < m["old_paper"]}
    return [("01_search_permit_1", bridge["SCN_D01S_search_permit_1"] + 20),
            ("02_search_permit_6", bridge["SCN_D01S_search_permit_6"] + 20),
            ("03_investigation_2_appraisals", m["inv"] + 30),
            ("04_book_third_refused", m["third"] + 4),
            ("05_notes_page", m["notes_page"] + 10),
            ("06_carry_8_no_E01", m["chosen"] + 4),
            ("07_carry_ninth_refused", m["ninth"] + 4),
            ("08a_debate_first_choosing", first_choose(at, m["begin"]) + 90),
            ("08b_debate_first_choice_made", m["chosen1"]),
            ("09_result_overlay_continue", m["result"] + 5),
            ("10_s08_first_line", m[next(k for k in m if k.startswith("s08_"))] + 10),
            ("11_result_screen", m["over"] + 10),
            ("12_s09_paper", m["s09"] + 10),
            ("13_s10_notes", m[next(k for k in m if k.startswith("s10_"))] + 10),
            ("14_s11", m["s11"] + 10),
            ("15_again_carry_7", m["again_chosen"] + 4),
            ("16_again_debate_first_choosing", first_choose(at, m["again_begin"]) + 90)]


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    tw = TempWatch().__enter__()
    try:
        subprocess.run([sys.executable, str(TESTS / "gen_d1s_chapter.py")], check=True, cwd=ROOT)
        info = json.loads((TESTS / f"{G.NAME}_ticks.json").read_text(encoding="utf-8"))
        G.build_harness()
        shots = plan(info)
        for lang in ("zh-TW", "en"):
            tmp = Path(tempfile.mkdtemp(prefix="d1sshots-"))
            try:
                at_ = ",".join(str(t) for t in sorted({t for _, t in shots}))
                p = subprocess.run([str(EXE), "shot", "--game", G.GAME, "--replay", str(TESTS / f"{G.NAME}.atrec"),
                                    "--at", at_, "--out", str(tmp), "--lang", lang, "--renderer", "wgpu",
                                    "--msaa", "4"],
                                   capture_output=True, cwd=ROOT, env=dict(os.environ, XTATRIUM_XTFRAME_DIR=XTFRAME))
                if p.returncode != 0:
                    raise SystemExit(f"shot failed: {p.stderr.decode('utf-8', 'replace')}")
                for name, t in shots:
                    shutil.copyfile(tmp / f"shot-{t:06d}.png", out / f"{name}_{'zh' if lang == 'zh-TW' else 'en'}.png")
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        for name, t in shots:
            print(f"{name}: tick {t}")
    finally:
        G.remove_harness()
    tw.__exit__(None, None, None)
    if tw.leaks:
        print("FAIL temp: " + ", ".join(tw.leaks))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
