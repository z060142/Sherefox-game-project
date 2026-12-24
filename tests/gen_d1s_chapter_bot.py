# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the whole-chapter recording of chapter 103 against the seeded opponent (docs/flows.md §4.16-4.17,
tests/README.md), for tests/check_d1s_chapter_bot.py.

tests/d1s_chapter_bot.atrec, the game itself (header "game": ".", run seed SEED; no harness, nothing pinned, so it
replays on a published copy of the game): one run of chapter 103 from the title, the version row `staged`:

1. the S01 paper, S02, S03, search_permit, the investigation (every hotspot; A01 and A04, then E02, refused; the notes
   page) and the carry screen (Ask Arthur, ref routes_acts FULL, Ask Arthur twice, a ninth that does not fit,
   confirm, yes): tests/gen_d1s_chapter.py's story / investigate / carry, as its first run of chapter 103 plays them;
2. the staged debate through tests/gen_d1s_chapter.py debate (tests/gen_d1s_play.py staged_play started by the carry
   screen's yes; route 1's entry picks), its rounds planned as tests/gen_d1s_play.py plans the bot run: the opponent
   is the engine's AI on the debate seed the screen draws from the run's rng (check_debate_v2.ui_debate_seed: no
   atrium.rng draw before the debate step, DRAWS_BEFORE), the player ref play.bot (gen_d1s_play.bot_rounds);
3. the result overlay's 繼續, S08, the result screen, S09, S10 and S11's back to the title (gen_d1_play.epilogue of the
   bot debate's final state).

Ticks, marks, shown lines, entry picks and seeds in tests/d1s_chapter_bot_ticks.json.

Usage (from the project root):
    uv run tests/gen_d1s_chapter_bot.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
sys.path.insert(0, str(ROOT / "ref" / "tests"))
import gen_d1_m3 as gm  # noqa: E402
import gen_d1_play as gd  # noqa: E402
import gen_d1s_chapter as GC  # noqa: E402
import gen_d1s_play as GS  # noqa: E402
from sherefox_ref.v2.resolve import resolve_round  # noqa: E402

NAME = "d1s_chapter_bot"
GAME = "."
SEED = GS.BOT_SEED                 # the run seed (the same as tests/d1s_bot.atrec)
DRAWS_BEFORE = 0                   # atrium.rng draws before the debate step (story, investigation, carry draw none)
DEBATE_SEED = GS.CV.ui_debate_seed(SEED, DRAWS_BEFORE)
TAIL = 60


def rounds() -> list:
    """The seeded debate: gen_d1s_play.bot_rounds, which plans on routes_acts route 1's loadout and the entry won
    with the debate seed of run seed BOT_SEED; the whole chapter hands over the same loadout and entry."""
    if DEBATE_SEED != GS.BOT_DEBATE_SEED:
        raise SystemExit(f"debate seed {DEBATE_SEED} != gen_d1s_play.BOT_DEBATE_SEED {GS.BOT_DEBATE_SEED}")
    if GC.LOADOUT != GS.RA.ROUTES["1"].loadout or GC.ENTRY != "won":
        raise SystemExit("the chapter's loadout or entry is not the bot run's (routes_acts route 1, won)")
    return GS.bot_rounds()


def final_state(rs: list):
    s, pa, oa = rs[-1]
    return resolve_round(s, pa, oa)[0]


def record() -> tuple[str, dict]:
    """(the recording's text, the ticks file's content)."""
    r = GC.Rec(GAME, SEED)
    GC.story(r)
    GC.investigate(r, gm.SPOTS, GC.LOADOUT.appraisals, third=True)
    GC.carry(r, GC.LOADOUT.carried, gm.ITEMS, full=True)
    rs = rounds()
    GC.debate(r, GC.LOADOUT, rs)
    gd.epilogue(r, final_state(rs))
    text = "\n".join(r.lines) + "\n"
    info = {"ticks": r.t + TAIL, "seed": SEED, "debate_seed": DEBATE_SEED,
            "entry": GS.entry_picks(GC.ENTRY, GS.ENTRY_SEED[GC.ROUTE]), "marks": r.marks, "shown": r.shown}
    return text, info


def main() -> int:
    text, info = record()
    (TESTS / f"{NAME}.atrec").write_text(text, encoding="utf-8", newline="\n")
    (TESTS / f"{NAME}_ticks.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
