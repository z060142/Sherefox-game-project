# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Replay tests/d1s_chapter_bot.atrec (tests/gen_d1s_chapter_bot.py: chapter 103 from the title to the title against
the seeded opponent, the game itself, no harness; docs/flows.md §4.16-4.17, tests/README.md) headless in zh-TW and
check it:

- fresh: the committed recording and ticks file equal what tests/gen_d1s_chapter_bot.py writes now (a stale or
  hand-edited recording fails here);
- the story, the investigation and the carry screen as tests/check_d1s_chapter.py checks its first run of chapter 103
  (its Checker: story, investigation, carry, first_screen: the debate's first choosing screen offers the reference
  model's table and bag for the loadout handed over);
- the staged debate: every step from S07 L001 to the last line after the debate, every choosing screen, the waits
  and the result overlay as tests/check_d1s_play.py checks its bot run (its check_run, on the debate seed the screen
  draws from run seed SEED); the outcome and grade are printed;
- the ending: the overlay's button 繼續, S08, the result screen, S09, S10, S11 and back to the title, against ref
  epilogue / results.compute of the seeded debate's final state (check_d1s_chapter's Checker.ending); the last tick
  shows the title;
- every D01 screen settled on its first visible tick (check_d1_full.check_settled); no stderr line; no temp files.

Usage (from the project root):
    uv run tests/check_d1s_chapter_bot.py [--gen]      (--gen: rewrite the recording first)
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
sys.path.insert(0, str(ROOT / "ref" / "tests"))
import check_d1_full as cf  # noqa: E402
import check_d1_m3 as cm  # noqa: E402
import check_d1_play as cd  # noqa: E402
import check_d1s_chapter as CC  # noqa: E402
import check_d1s_play as cs  # noqa: E402
import check_playthrough as cp  # noqa: E402
import gen_d1_m3 as gm  # noqa: E402
import gen_d1s_chapter as GC  # noqa: E402
import gen_d1s_chapter_bot as G  # noqa: E402
import gen_d1s_play as GS  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import compile_game  # noqa: E402

LANG = "zh-TW"


def fresh(info: dict) -> list[str]:
    text, want = G.record()
    got = (TESTS / f"{G.NAME}.atrec").read_text(encoding="utf-8").replace("\r\n", "\n")
    bad = []
    if got != text:
        a, b = got.split("\n"), text.split("\n")
        i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        bad.append(f"fresh: tests/{G.NAME}.atrec is stale (line {i + 1}: {a[i] if i < len(a) else '<end>'!r}, "
                   f"the generator writes {b[i] if i < len(b) else '<end>'!r}); run tests/gen_d1s_chapter_bot.py")
    if json.loads(json.dumps(want)) != info:
        bad.append(f"fresh: tests/{G.NAME}_ticks.json is stale; run tests/gen_d1s_chapter_bot.py")
    return bad


def check(info: dict) -> tuple[list[str], str]:
    m = info["marks"]
    events, err = cd.run(G.NAME, G.GAME, info["ticks"], LANG)
    at = cm.At(cp.Trace(events), events)
    at.marks = m
    rounds = G.rounds()
    final = G.final_state(rounds)
    # the story, the investigation, the carry and the ending: check_d1s_chapter's checks of its first run of 103
    c = CC.Checker(at, LANG, m, info["shown"])
    c.bad += cf.check_settled(at)
    c.story("", 0, info["ticks"])
    c.investigation("", GC.LOADOUT.appraisals, third=True)
    c.carry("", gm.ITEMS, GC.LOADOUT.carried, ["L008", "L007", "L012"], full=True)
    c.first_screen("", m["begin"], GC.LOADOUT)
    keep = GS.forced                  # Checker.ending takes the final state from GS.forced(route): the seeded rounds
    GS.forced = lambda route: rounds
    try:
        c.ending()
    finally:
        GS.forced = keep
    bad = list(c.bad)
    # the staged debate: check_d1s_play's check of the bot run (on this replay's trace, not a second run)
    keep_run = cs.run
    cs.run = lambda rec, game, ticks, lang: (at, err)
    try:
        bad += cs.check_run(f"debate[{LANG}]", G.NAME, G.GAME, info["ticks"], m, GC.ENTRY, info["entry"], rounds,
                            LANG, info["debate_seed"])
    finally:
        cs.run = keep_run
    last = at.tr.ticks[-1]
    if "title" not in last[2] or {"vn", "paper", "d1sdebate", "d1result", "d1end", "d1inv", "d1carry"} & last[2]:
        bad.append(f"the last tick {last[0]}: visible {sorted(last[2])} (want the title screen)")
    noise = [ln for ln in err.split("\n") if ln.strip() and not ln.startswith("render: off")]
    if noise:
        bad.append("stderr: " + " | ".join(noise[:5]))
    summary = (f"seed {info['seed']} (debate seed {info['debate_seed']}), {len(rounds)} rounds, outcome "
               f"{final.outcome}, grade {final.grade}; {c.summary}")
    return bad, summary


def main() -> int:
    t0 = time.perf_counter()
    compile_game()
    tw = TempWatch().__enter__()
    bad: list[str] = []
    if "--gen" in sys.argv[1:]:
        subprocess.run([sys.executable, str(TESTS / "gen_d1s_chapter_bot.py")], check=True, cwd=ROOT)
    info = json.loads((TESTS / f"{G.NAME}_ticks.json").read_text(encoding="utf-8"))
    bad += fresh(info)
    b, summary = check(info)
    print(f"{'PASS' if not b else 'FAIL'} chapter 103 from the title to the title against the seeded opponent "
          f"[{LANG}], {info['ticks']} ticks: {summary}")
    bad += b
    tw.__exit__(None, None, None)
    if tw.leaks:
        bad.append("temp: left behind: " + ", ".join(tw.leaks))
    for x in bad[:40]:
        print("FAIL " + x)
    n = cs.COUNT
    print(f"debate: steps {n['steps']} (scene rows {n['rows']}), title cards {n['cards']}, rounds {n['rounds']}, "
          f"warnings {n['warn']} + bag probes {n['warnB']}, previews {n['pv']}, clicks {n['clicks']}")
    print(f"{time.perf_counter() - t0:.0f} s")
    print("ok" if not bad else f"FAILED: {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
