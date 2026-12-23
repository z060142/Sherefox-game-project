# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the stage showcase recording (v2 stage prototype; docs/flows.md §4.12 stage, tests/README.md) for
tests/check_d1_stage.py: from the title, the second dev chip (開發：演出試作, chapter 102's d1show step), then a click
per scene row of the showcase's playlist (steps.arg; the rows d1Stage.showcase keeps) and per operation card (a
playlist entry ops_<step>, d1Ops: it waits for the click), none on a title-card row (the card plays CARD ticks and the
scene goes on by itself), and the wait after the last row back to the title.

- tests/d1_stage.atrec
- tests/d1_stage_ticks.json: `ticks` (the run's length), `rows` ([row id or ops_<step>, the tick by which it shows]),
  `clicks` ({row id or ops_<step>: the tick of the click that ends it}), `beats` (the tick of each beat's screenshot:
  see beat_ticks) and `ops_beats` (the operation cards and the rows around them: see ops_beats).

Usage (from the project root):
    uv run tests/gen_d1_stage.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
import gen_d1_play as gd  # noqa: E402

TITLE_STAGE = (654, 652)   # Title.dc.html #btn-stage-dev
CLICK_XY = (900, 400)      # D1Debate #hit (the whole screen while the stage plays)
FIRST = 24                 # the chip -> the first row (step begins next tick, the player starts 0.05 s later)
READ = 80                  # ticks a row stays before the click
NEXT = 12                  # click -> the next row shows
CARD = 132                 # a card row: 1.8 s (108 ticks), then the next row shows by itself
TAIL = 90                  # the last click -> the title


def playlist() -> list[str]:
    steps = json.loads((ROOT / "data" / "steps.json").read_text(encoding="utf-8"))
    return next(s["arg"] for s in steps if s["kind"] == "d1show").split(",")


def ops_cards() -> dict[str, dict]:
    """The operation cards (data/d1Ops.json) by playlist id (ops_<step>)."""
    return {r["id"]: r for r in json.loads((ROOT / "data" / "d1Ops.json").read_text(encoding="utf-8"))}


def showcase_rows() -> list[dict]:
    """The showcase in order: the d1Stage rows it plays and its operation cards (the d1Ops row, `id` ops_<step>)."""
    rows = json.loads((ROOT / "data" / "d1Stage.json").read_text(encoding="utf-8"))
    ops = ops_cards()
    out = []
    for scene in playlist():
        if scene in ops:
            out.append(ops[scene])
        else:
            out += [r for r in rows if r["scene"] == scene and r["showcase"]]
    return out


def beat_ticks(marks: list[tuple[dict, int]]) -> dict[str, int]:
    """Screenshot ticks (tests/check_d1_stage.py --shots): a title card 60 ticks in (mid-hold), the other beats 12 ticks
    in (the 250 ms cross-fades and the 200 ms entries are over; the speed lines and the shake still play): the entry's
    opening, an entry answer, the entry won, the method's title card, a method_land row with a bystander in the
    centre, the method_cut_06A rows with speed / shake / zoom, the method won."""
    beats: dict[str, int] = {}

    def first(pred, name, dt=12):
        hit = [t for r, t in marks if pred(r)]
        if hit:
            beats[name] = hit[0] + dt
    marks = [(r, t) for r, t in marks if not r["id"].startswith("ops_")]
    first(lambda r: r["scene"] == "entry_open" and r["spot"], "entry_open")
    first(lambda r: r["scene"].startswith("entry_answer") and r["shake"], "entry_answer", 6)
    first(lambda r: r["scene"] == "entry_win", "entry_win")
    first(lambda r: r["card"], "method_card", 60)
    first(lambda r: r["scene"].startswith("method_land") and r["slot_c"] and r["who"] and r["focus"] == 2, "method_land")
    for fx, dt in (("speed", 6), ("shake", 6), ("zoom", 16)):
        first(lambda r, fx=fx: r["scene"] == "method_cut_06A" and r[fx], f"method_cut_06A_{fx}", dt)
    first(lambda r: r.get("scene") == "method_win" and r["spot"] and r["who"] == "", "method_win")
    return beats


def ops_beats(marks: list[tuple[dict, int]]) -> dict[str, int]:
    """Screenshot ticks of the operation cards (30 ticks in) and of the rows around the noted claim: method_noted_E11,
    each deflect_method row, the recall row with the claim filled in, an act1_land_11 row with Irene in the centre."""
    beats: dict[str, int] = {}
    for r, t in marks:
        if r["id"].startswith("ops_"):
            beats[f"card_{r['step']}"] = t + 30
        elif r["scene"] in ("method_noted_E11", "deflect_method") or r["id"] == "recall:1":
            beats[r["id"].replace(":", "_")] = t + 20
    irene = [t for r, t in marks if r.get("scene") == "act1_land_11" and r["slot_c"] == "irene"]
    beats["act1_land_11_irene"] = irene[0] + 20
    return beats


def main() -> int:
    rows = showcase_rows()
    rec = gd.Rec(".")
    rec.click("title", TITLE_STAGE)
    t = rec.t + FIRST
    marks: list[tuple[dict, int]] = []
    clicks: dict[str, int] = {}
    for r in rows:
        marks.append((r, t))
        if r.get("card"):
            t += CARD
        else:   # a row or an operation card: it waits for the click
            rec.click("d1debate", CLICK_XY, wait=t + READ - rec.t)
            clicks[r["id"]] = rec.t
            t = rec.t + NEXT
    end = t + TAIL
    (TESTS / "d1_stage.atrec").write_text("\n".join(rec.lines) + "\n", encoding="utf-8", newline="\n")
    ticks = {"ticks": end, "rows": [[r["id"], tt] for r, tt in marks], "clicks": clicks, "beats": beat_ticks(marks),
             "ops_beats": ops_beats(marks)}
    (TESTS / "d1_stage_ticks.json").write_text(json.dumps(ticks, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote tests/d1_stage.atrec ({len(rows)} rows, {end} ticks), tests/d1_stage_ticks.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
