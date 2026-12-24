# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the v2 demo D01 debate recordings (docs/flows.md §4.12, tests/README.md) and their forced-opponent harnesses.

Every recording starts at the title, chooses the version row old_debate (gen_d1_play.choose) and plays the D01 debate by clicking the d1debate screen
(action, evidence, claim, target, cover, lock; a click per text step of the playback, ref lines.round_steps), then (4.4) the S07 lines after it, the result
step (S08 lines, the result screen), the S09 paper, S10 Arthur's notes and the S11 placeholder's back to title:

- tests/d1_routeA.atrec (tests/d1play_harnessA): ref route A (ch §12.1), the opponent's moves pinned by the harness
  (the engine's d1OppAct / d1OppCard test hook, debate-engine-v2 §2.1): a clean Break, grade 1 in 9 rounds.
- tests/d1_routeB.atrec, tests/d1_routeC.atrec (tests/d1play_harnessB, C): ref routes B (talking board, seize his
  words, guilt over the threshold: he gives up) and C (sophistry, Irene's parentage, the picked-up keys as his last
  card, a win after a second endgame).
- tests/d1_routeD.atrec (tests/d1play_harnessD): ref route D (ch §12.4: a Reverse Break and a failed last card, a
  loss in 8 rounds); the harness also replaces the fixed loadout of the version row old_debate with route D's
  (build_harness).
- tests/d1_bot.atrec (the game itself, run seed BOT_SEED): nothing pinned. The opponent is the engine's AI on the
  debate seed the debate UI draws from the run's rng (BOT_DEBATE_SEED, tests/check_debate_v2.py ui_debate_seed: the
  first atrium.rng value of the run); the player's moves are ref play.bot's against ref policy.decide on that seed,
  so the recording is valid only while the engine and ref draw the same numbers.
- tests/d1_shots.atrec (tests/d1play_harnessA, route A): round 8 (the Break) clicked slowly (SLOW_GAP), for the
  screenshots of tests/check_d1_play.py --shots.
- tests/d1_twiceA.atrec, tests/d1_twiceD.atrec (v2 demo E6): route A (a win) / D (a loss) as above, back to the title,
  then the version row old_debate again up to the second debate's round 1 (its first ticks: check_d1_play; its music:
  check_music).

Usage (from the project root):
    uv run tests/gen_d1_play.py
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
import check_debate_v2 as CV  # noqa: E402
import gen_playthrough as gp  # noqa: E402
from sherefox_ref.v2 import known as K  # noqa: E402
from sherefox_ref.v2 import routes as RT  # noqa: E402
from sherefox_ref.v2.model import PA, initial_state  # noqa: E402
from sherefox_ref.v2.resolve import resolve_round  # noqa: E402

STEP = 1 / 60
GAP = 8
BOT_SEED = 3
BOT_DEBATE_SEED = CV.ui_debate_seed(BOT_SEED)  # no atrium.rng draw before the debate starts
# ui/boards/project/D1Debate.dc.html (1280x720 logical; the sheet is at 0, 0)
ACT_XY = {1: (107, 664), 2: (295, 664), 3: (469, 664), 4: (657, 664), 5: (432, 664), 6: (642, 664), 7: (432, 664)}
GUARD_XY = (847, 664)
LOCK_XY = (1157, 664)
SKIP_XY = (900, 580)      # #hit during playback; nothing there while choosing
RES_NEXT_XY = (1038, 650)  # D1Result #btn-next (繼續)
PAPER_XY = (640, 400)      # Paper: a click anywhere turns / ends the page
END_BACK_XY = (640, 640)   # D1End #btn-back (E8: UI_V2_BACK_TITLE)
END_STRAY_XY = (640, 250)  # D1End: the newspaper's silhouette (nothing to click)
PA_ACT = {PA.ARGUE: 1, PA.INTERCEPT: 2, PA.DISMANTLE: 3, PA.STALL: 4, PA.CUT: 5, PA.ACCEPT: 6, PA.LAST_STAND: 7}
VN_XY = (640, 300)        # Vn #hit (the S07 lines before and after the debate)
VN_WAIT = 30              # ticks between vn clicks (the standees' fade-in is over)
# The playback (docs/flows.md §4.12): a step that shows text waits for the advance click; the records without text
# (numbers only, a cut-in only, nothing) go on after their dwell. So a round gets exactly one click per text step (ref
# lines.round_steps, text_steps), each ADV_GAP after the one before: longer than the records without text that can
# follow a step, so that every click lands on a waiting text step.
ADV_GAP = 150             # measured: at most 102 ticks from a click to the next text step (a 1.6 s cut-in alone)
OPEN_WAIT = 40            # the last S07 line before -> the click on L004 (shown about 0.2 s after it)
SLOW_GAP = 300            # a round clicked slowly (the review screenshots: each step and its cut-in in full)
ROUND_TAIL = 200          # after the last click: the records without text after it, the hold (0.6 s), the lists


def choose(rec: "Rec", version: str, wait: int = GAP) -> None:
    """The title's v2 entry, then the version panel's row `version` (data/versions.json id) MENU_WAIT ticks later;
    rec.t ends at the row's click (the version starts on the next tick)."""
    rec.click("title", gp.TITLE_V2, wait)
    rec.click("title", gp.menu_row_xy(gp.VERSIONS.index(version)), gp.MENU_WAIT)


def ev_xy(i: int) -> tuple[int, int]:
    return 110, 188 + 22 * i + (10 if i < 9 else 4)      # #evs rows 20 + 2 gap; row 9 is clipped at 400


def claim_xy(j: int) -> tuple[int, int]:
    return 378, 188 + 52 * j + 24                          # #cls rows 48 + 4 gap


def chain_xy(k: int) -> tuple[int, int]:
    return 20 + 112 * k + 53, 114                          # #ochain chips 106 + 6 gap


def picker(s) -> list[tuple[str, list[str]]]:
    """The claim picker as the UI shows it: (evidence, its claims) in d1ClaimList order (抓住他的話 first)."""
    out: list[tuple[str, list[str]]] = []
    for v in K.claim_list(s):
        ev = "CATCH" if K.is_catch(v.id) else s.ch.claims[v.id].evidence
        if not out or out[-1][0] != ev:
            if any(e == ev for e, _ in out):
                raise SystemExit(f"picker: evidence {ev} is not contiguous")
            out.append((ev, []))
        out[-1][1].append(v.id)
    return out


class Rec:
    def __init__(self, game: str, seed: int = 1) -> None:
        self.lines = [json.dumps({"atrec": 1, "step": STEP, "seed": seed, "game": game})]
        self.t = 0
        self.marks: dict[str, int] = {}
        self.memo = None      # the debate's ref lines.Memo (opening() starts one): the once-per-debate lines

    def click(self, ui: str, xy, wait: int = GAP) -> None:
        self.t += wait
        x, y = xy
        self.lines.append(json.dumps({"t": self.t, "u": [[ui, "pd", x, y, 0, 1], [ui, "pu", x, y, 0]]}))

    def hover(self, ui: str, xy, wait: int = GAP) -> None:
        """E8: the pointer moves onto xy (no button): what it is on shows its description."""
        self.t += wait
        x, y = xy
        self.lines.append(json.dumps({"t": self.t, "u": [[ui, "pm", x, y]]}))

    def at(self, dt: int, events) -> None:
        """gen_playthrough.Recording's interface (its story steps: tests/gen_d1_full.py v1_first, v2 demo E6)."""
        self.t += dt
        self.lines.append(json.dumps({"t": self.t, "u": events}, ensure_ascii=False))

    def advance(self, n: int, steps: int, gap: int = ADV_GAP, ui: str = "d1debate") -> None:
        """`steps` advance clicks on the playback (round n; marks adv<n>: their ticks)."""
        for _ in range(steps):
            self.click(ui, SKIP_XY, gap)
            self.marks.setdefault(f"adv{n}", []).append(self.t)

    def round(self, s, pa, n: int, oa, gap: int = ADV_GAP, hold: int = 0) -> None:
        """Round n chosen and locked, then one click per text step (`hold`: no input for that many ticks first)."""
        act = PA_ACT[pa.kind]
        self.click("d1debate", ACT_XY[act], 12)
        if pa.claim is not None:
            pk = picker(s)
            claim = f"CATCH:{s.catch_card}" if pa.claim == "CATCH" else pa.claim
            ev = "CATCH" if claim.startswith("CATCH") else s.ch.claims[claim].evidence
            i = [e for e, _ in pk].index(ev)
            self.click("d1debate", ev_xy(i))
            self.click("d1debate", claim_xy(pk[i][1].index(claim)))
        chain = [nd.card for nd in s.opp_chain]
        if pa.target in chain:   # route D's last card names L1, which is no longer on his chain: no target (same loss)
            self.click("d1debate", chain_xy(chain.index(pa.target)))
        if pa.guard:
            self.click("d1debate", GUARD_XY)
        self.marks[f"chosen{n}"] = self.t + 4
        self.click("d1debate", LOCK_XY)
        self.marks[f"lock{n}"] = self.t
        self.t += hold
        self.advance(n, text_steps(s, pa, oa, self.memo), gap)
        self.t += ROUND_TAIL

    def write(self, name: str, tail: int) -> int:
        (TESTS / f"{name}.atrec").write_text("\n".join(self.lines) + "\n", encoding="utf-8", newline="\n")
        return self.t + tail


def text_steps(s, pa, oa, memo) -> int:
    """The number of text steps the playback shows for one round (ref lines.round_steps, the steps the checks compare
    with the screen; it updates the debate's `memo`)."""
    from sherefox_ref.v2 import lines as LN
    s2, ev = resolve_round(s, pa, oa)
    return len(LN.round_steps(s, pa, oa, ev, s2, memo))


def forced(route) -> list:
    """(state before, player action, opponent action) per round of a ref route (forced replay); `route` is a name
    of ref routes.py or a Route (tests/check_d1_lines.py's scenarios)."""
    rt = RT.ROUTES[route] if isinstance(route, str) else route
    s = initial_state(rt.loadout)
    out = []
    for pa, oa, _ in rt.rounds:
        if s.outcome:
            break
        out.append((s, pa, oa))
        s, _ = resolve_round(s, pa, oa)
    return out


def opening(rec: Rec) -> None:
    """The d1debate step has begun: S07 L001-L003 on the vn (a click each), then the debate screen with S07 L004 (it
    waits for its click) before round 1 (v2 demo 4.3, docs/flows.md §4.12). A new debate: a new ref lines.Memo."""
    from sherefox_ref.v2 import lines as LN
    rec.memo = LN.Memo()
    for lid in LN.PRE_LINES:
        rec.marks[f"pre_{lid}"] = rec.t + 20
        rec.click("vn", VN_XY, VN_WAIT)
    rec.marks["start"] = rec.t
    rec.t += OPEN_WAIT
    rec.click("d1debate", SKIP_XY, 0)
    rec.marks["adv0"] = [rec.t]
    rec.t += 60


def outro(rec: Rec, outcome: str | None) -> None:
    """After the last round: S07's lines after a win / a loss on the vn (a click each); the step ends after them."""
    from sherefox_ref.v2 import lines as LN
    if outcome is None:
        return
    rec.marks["post"] = rec.t
    for lid in LN.outro(outcome):
        rec.marks[f"post_{lid}"] = rec.t + 20
        rec.click("vn", VN_XY, VN_WAIT)
    rec.t += 30


def final_state(rounds: list):
    s, pa, oa = rounds[-1]
    return resolve_round(s, pa, oa)[0]


def epilogue(rec: Rec, final, back: bool = True) -> None:
    """After S07's lines (v2 demo 4.4, docs/flows.md §4.15): the result step's S08 lines on the vn (ref epilogue: the
    lines the engine picks), the result screen (mark `over`), 繼續, the S09 paper (one click), S10 Arthur's notes on
    the vn, the S11 placeholder and (back) its back to title (mark `back`)."""
    from sherefox_ref.v2.epilogue import epilogue as ep
    e = ep(final)
    for lid in e.s08:
        rec.marks[f"s08_{lid}"] = rec.t + 20
        rec.click("vn", VN_XY, VN_WAIT)
    rec.marks["over"] = rec.t + 40
    rec.t += 60
    rec.click("d1result", RES_NEXT_XY, 0)
    rec.marks["s09"] = rec.t + 40
    rec.t += 70
    rec.click("paper", PAPER_XY, 0)
    for lid in e.s10:
        rec.marks[f"s10_{lid}"] = rec.t + 20
        rec.click("vn", VN_XY, VN_WAIT)
    rec.marks["s11"] = rec.t + 80
    rec.t += 100
    # E8 (design ruling): S11 stays until its button (UI_V2_BACK_TITLE) is pressed: a click beside it and a wait first
    rec.click("d1end", END_STRAY_XY, 0)
    rec.t += 240
    rec.marks["s11_stay"] = rec.t
    if back:
        rec.click("d1end", END_BACK_XY, 0)
        rec.marks["back"] = rec.t + 30
        rec.t += 40


def play(rec: Rec, rounds: list, slow: set[int] = frozenset(), outcome: str | None = None, final=None,
         holds: dict[int, int] | None = None) -> None:
    """The debate from the title: `rounds` = [(state before, player action, opponent action)]; rounds in `slow` are
    clicked SLOW_GAP apart; holds[n] = ticks without input after round n's lock."""
    choose(rec, "old_debate", 40)
    rec.t += 40
    opening(rec)
    for n, (s, pa, oa) in enumerate(rounds, start=1):
        rec.round(s, pa, n, oa, SLOW_GAP if n in slow else ADV_GAP, (holds or {}).get(n, 0))
    rec.marks["end"] = rec.t
    outro(rec, outcome)
    if outcome is not None:
        epilogue(rec, final or final_state(rounds))


def again(rec: Rec) -> None:
    """v2 demo E6: after a debate and back to the title, the version row old_debate again: S07 L001-L003, the new
    debate's first ticks (marks `again_start`, `again_pre_*`) and its round 1 shown (mark `again_r1`)."""
    before = dict(rec.marks)
    choose(rec, "old_debate", 40)
    rec.t += 40
    opening(rec)
    for k in [k for k in rec.marks if k == "start" or k.startswith("pre_")]:
        rec.marks[f"again_{k}"] = rec.marks[k]
        rec.marks[k] = before[k]
    rec.marks["again_r1"] = rec.t + 20
    rec.t += 40


def bot_rounds(bot) -> list:
    """(state before, player action, his action) per round of the seeded bot run (check_debate_v2.play_debate: his
    move is ref policy.decide on the debate seed, drawn in the same order here)."""
    from sherefox_ref.v2.policy import RngChooser, decide
    from sherefox_ref.v2.rng import DebateRng
    ch = RngChooser(DebateRng(bot.seed))
    out = []
    for pa, _, s, s2, ev, _ in bot.steps:
        oa = decide(s, ch).action
        if resolve_round(s, pa, oa) != (s2, ev):
            raise SystemExit("bot_rounds: the replay differs from check_debate_v2.play_debate")
        out.append((s, pa, oa))
    return out


def outcome_of(rounds: list) -> str | None:
    s, pa, oa = rounds[-1]
    return resolve_round(s, pa, oa)[0].outcome


# ------------------------------------------------------------------------------------------------ harness

def harness_dir(route: str) -> Path:
    return TESTS / f"d1play_harness{route}"


def build_harness(route: str, rt=None, out: Path | None = None, pin: bool = True) -> None:
    """tests/d1play_harness<route>/ (or `out`): a copy of the game with one more flow (d1test, before the D01 engine)
    that writes the route's pinned opponent move of the round into the engine's test hook d1OppAct / d1OppCard
    (pin=False: nothing is pinned, his own AI plays; tests/check_d1_fuzz.py), and replaces the fixed loadout of the
    version row old_debate with the route's 20 ms after that row's click (the debate starts 100 ms after it, so the
    engine reads this loadout). Game paths may not leave the game directory, so it is a copy."""
    out = out or harness_dir(route)
    for sub in ("flows", "data", "strings", "ui", "audio"):
        shutil.rmtree(out / sub, ignore_errors=True)
    out.mkdir(exist_ok=True)
    shutil.copytree(ROOT / "flows", out / "flows")
    shutil.copytree(ROOT / "data", out / "data")
    shutil.copytree(ROOT / "strings", out / "strings")
    shutil.copytree(ROOT / "ui" / "bundle", out / "ui" / "bundle")
    shutil.copytree(ROOT / "audio", out / "audio")
    game = json.loads((ROOT / "game.json").read_text(encoding="utf-8"))
    rt = rt or RT.ROUTES[route]
    lo = rt.loadout
    # started by a click on the title's version row old_debate only (its index in the versions table)
    nodes = [{"id": "late", "type": "timer", "params": {"interval": 0.02, "autostart": False, "repeat": False}},
             {"id": "isDev", "type": "compare", "params": {"op": "eq"}},
             {"id": "devIdx", "type": "constant", "params": {"value": gp.VERSIONS.index("old_debate")}},
             {"id": "devGo", "type": "state", "params": {"initial": "a", "states": ["a", "b"], "transitions": [
                 {"from": "a", "on": "go", "to": "b"}, {"from": "b", "on": "go", "to": "a"}]}}]
    edges = [{"from": "ui#title.version", "to": "isDev.a"}, {"from": "devIdx.out", "to": "isDev.b"},
             {"from": "isDev.out", "to": "devGo.guard"}, {"from": "ui#title.version.emitted", "to": "devGo.go"},
             {"from": "devGo.changed", "to": "late.start"}]
    if pin:
        rows = [{"id": str(n), "act": oa.kind.value, "card": oa.card or ""}
                for n, (_, _, oa) in enumerate(forced(rt), start=1)]
        (out / "data" / "flow" / "d1test.json").write_text(
            "[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n", encoding="utf-8", newline="\n")
        game["tables"]["d1test"] = "data/flow/d1test.json"
        nodes += [
            {"id": "rnd", "type": "toString", "params": {"decimals": 0}},
            {"id": "row", "type": "atrium.table.find", "params": {"table": "d1test", "column": "id"}},
            {"id": "act", "type": "atrium.table.get", "params": {"table": "d1test", "column": "act", "type": "string"}},
            {"id": "card", "type": "atrium.table.get",
             "params": {"table": "d1test", "column": "card", "type": "string"}},
        ]
        edges += [
            {"from": "world.d1Round", "to": "rnd.in"},
            {"from": "rnd.out", "to": "row.value"},
            {"from": "row.row", "to": "act.row"},
            {"from": "row.row", "to": "card.row"},
            {"from": "act.value", "to": "world.d1OppAct"},
            {"from": "card.value", "to": "world.d1OppCard"},
        ]
    for coll, items in (("d1Carry", lo.carried), ("d1Appraised", lo.appraisals), ("d1Notes", lo.notes)):
        nodes.append({"id": f"k_{coll}", "type": "constant", "params": {"value": ",".join(items)}})
        nodes.append({"id": f"clr_{coll}", "type": "atrium.coll.clear", "params": {"name": coll}})
        nodes.append({"id": f"add_{coll}", "type": "atrium.coll.addAll", "params": {"name": coll, "separator": ","}})
        edges.append({"from": "late.tick", "to": f"clr_{coll}.trigger"})
        edges.append({"from": f"k_{coll}.out", "to": f"add_{coll}.text"})
        edges.append({"from": "late.tick", "to": f"add_{coll}.trigger"})
    (out / "flows" / "d1test.xtflow").write_text(json.dumps({"version": 1, "nodes": nodes, "edges": edges},
                                                            indent=1) + "\n", encoding="utf-8", newline="\n")
    flows = game["flows"]
    flows.insert(flows.index("flows/d01_debate_engine.xtflow"), "flows/d1test.xtflow")
    (out / "game.json").write_text(json.dumps(game, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                   newline="\n")


RECORDINGS = (("d1_routeA", "A", set()), ("d1_routeB", "B", set()), ("d1_routeC", "C", set()),
              ("d1_routeD", "D", set()), ("d1_shots", "A", {8}))
# tests/check_d1_play.py check_wait: route A's round 1 is left alone this long after its lock (its first text step must
# still be on screen 15 s later)
WAIT_ROUND, WAIT_TICKS = 1, 16 * 60
ROUTES = ("A", "B", "C", "D")
TWICE = (("d1_twiceA", "A"), ("d1_twiceD", "D"))


def main() -> int:
    ticks = {}
    for route in ROUTES:
        build_harness(route)
    for name, route, slow in RECORDINGS:
        r = Rec(f"tests/d1play_harness{route}")
        play(r, forced(route), slow, outcome_of(forced(route)),
             holds={WAIT_ROUND: WAIT_TICKS} if name == "d1_routeA" else None)
        ticks[name] = r.write(name, 60)
        ticks[name + "_marks"] = r.marks
    # v2 demo E6: a whole debate (a win, a loss), back to the title, the version row old_debate again (V1 first tick,
    # V2 music)
    for name, route in TWICE:
        r = Rec(f"tests/d1play_harness{route}")
        play(r, forced(route), outcome=outcome_of(forced(route)))
        again(r)
        ticks[name] = r.write(name, 60)
        ticks[name + "_marks"] = r.marks
    bot = CV.play_debate("bot", RT.ROUTES["A"].loadout, BOT_DEBATE_SEED)
    r = Rec(".", BOT_SEED)
    play(r, bot_rounds(bot), outcome=bot.steps[-1][3].outcome, final=bot.steps[-1][3])
    ticks["d1_bot"] = r.write("d1_bot", 60)
    ticks["d1_bot_marks"] = r.marks
    (TESTS / "d1_ticks.json").write_text(json.dumps(ticks, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
