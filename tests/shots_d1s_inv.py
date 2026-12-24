# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Review screenshots of chapter 103's investigation writing (docs/flows.md §4.18) from the check's recordings
(tests/gen_d1s_inv.py), zh-TW and English, wgpu with msaa 4: a hotspot's note at its steps (description and Arthur,
then her thought) for an item and for a hotspot-only thought, each talk's first line and a line spoken by the person on
the right, a repeat line, waiting thoughts playing (after a talk, after an appraisal), a card with thoughts and the
private views in the new wording.

Usage (from the project root):
    uv run tests/shots_d1s_inv.py OUT_DIR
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
import gen_d1s_inv as G  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import EXE, XTFRAME  # noqa: E402


def plan(info: dict) -> dict[str, list[tuple[str, int]]]:
    def at(run: str, label: str, last: bool = False) -> int:
        ts = [e["t"] for e in info[run]["exp"] if e["label"] == label]
        return ts[-1] if last else ts[0]
    one = [("01_hotspot_E03_step1", at("inv1", "HS10:1")), ("02_hotspot_E03_step2_thought", at("inv1", "HS10:2")),
           ("03_hotspot_HS07_step1", at("inv1", "HS07:1")), ("04_hotspot_HS07_step2_thought", at("inv1", "HS07:2"))]
    for n, (spot, talk) in enumerate(G.TALK.items(), start=5):
        rows = G.talk_rows(talk["sceneKey"])
        right = next(r for r in rows if r["focus"] == 3)
        one += [(f"{n:02d}a_{talk['scene']}_first", at("inv1", f"{spot}:{rows[0]['id']}")),
                (f"{n:02d}b_{talk['scene']}_right_speaks", at("inv1", f"{spot}:{right['id']}"))]
    one += [("12_after_talk_baskerville_got", at("inv1", "pend:E05_FOUND")),
            ("13_repeat_line_irene", at("inv1", "HS02:repeat")),
            ("14_late_thought_after_talk_E09_OBS01", at("inv1", "pend:E09_OBS01")),
            ("15_appraisal_A01_arthur", at("inv1", "E01:arthur")),
            ("16_appraisal_A01_her_line", at("inv1", "E01:her")),
            ("17_card_E01_thoughts_views", at("inv1", "E01:card")),
            ("18_card_E10_no_appraisal_row", at("inv1", "E10:card"))]
    two = [("19_late_thought_E02_PN3_note_first", at("inv2", "pend:E02_PN3")),
           ("20_A01_left_plays_in_investigation", at("inv2", "pend:E01_A01")),
           ("21_card_E02_three_thoughts", at("inv2", "E02:card", last=True))]
    return {"d1s_inv1": one, "d1s_inv2": two}


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    tw = TempWatch().__enter__()
    subprocess.run([sys.executable, str(TESTS / "gen_d1s_inv.py")], check=True, cwd=ROOT)
    info = json.loads((TESTS / "d1s_inv_ticks.json").read_text(encoding="utf-8"))
    for rec, shots in plan(info).items():
        for lang in ("zh-TW", "en"):
            tmp = Path(tempfile.mkdtemp(prefix="d1sshots-"))
            try:
                at_ = ",".join(str(t) for t in sorted({t for _, t in shots}))
                p = subprocess.run([str(EXE), "shot", "--game", ".", "--replay", str(TESTS / f"{rec}.atrec"),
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
            print(f"{rec} {name}: tick {t}")
    tw.__exit__(None, None, None)
    if tw.leaks:
        print("FAIL temp: " + ", ".join(tw.leaks))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
