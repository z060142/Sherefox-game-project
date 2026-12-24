# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the staged debate recordings (docs/flows.md §4.16, tests/README.md) and their forced-opponent harnesses.

Every recording starts at the title, chooses the version row staged_debate (chapter 103, the fixed loadout of ref
routes_acts route 1) and plays the staged debate on the d1sdebate screen: S07 L001, the entry exchange (a click per
text step, a click on an observation card for each of her picks), S07 L004 and the first stage's opening, the rounds
(action, evidence, claim, target, cover; 問亞瑟的意見 (ASK_XY) after the choice; lock; a click per text step of the
playback, ref lines.round_steps with the claim scenes on, CLAIM_SCENES; the host's line before a stage's last round,
ref lines.press_steps), the lines after the debate and the result overlay's 回到標題:

- tests/d1s_route<n>.atrec (tests/d1splay_harness<n>), n = 1..8: ref routes_acts route n, the opponent's moves pinned
  by the harness (the engine's d1sOppAct / d1sOppCard test hook), preceded by its entry (won or lost as the route
  says; the picks from check_debate_v2.entry_run on a fixed Python seed: some won entries have wrong picks).
- tests/d1s_routec<n>.atrec (tests/d1splay_harnessc<n>), the coverage routes COVER: seeded debates of the oracle's
  coverage test (ref/tests/drama_sim.py: player, carry set, seed; its entry picks) replayed with the opponent pinned
  the same way, chosen by greedy cover so that the routes, the bot run and these reach every scene the oracle reaches.
- tests/d1s_bot.atrec (the game itself, run seed BOT_SEED): nothing pinned; the opponent is the engine's AI on the
  debate seed the screen draws from the run's rng (check_debate_v2.ui_debate_seed: the first atrium.rng value), the
  player is ref play.bot (check_debate_v2.staged_play_debate), the entry won with the picks of entry_run.
- tests/d1s_twice.atrec (harness 1): route 1, back to the title, the row staged_debate again up to the second
  debate's round 1 (its first ticks: check_d1s_play).

Usage (from the project root):
    uv run tests/gen_d1s_play.py
"""

from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
sys.path.insert(0, str(ROOT / "ref" / "tests"))
import check_debate_v2 as CV  # noqa: E402
import drama_sim as DS  # noqa: E402
import gen_d1_play as gd  # noqa: E402
import gen_playthrough as gp  # noqa: E402
from sherefox_ref.v2 import known as K  # noqa: E402
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2.data import load_chapter  # noqa: E402
from sherefox_ref.v2.model import PA, initial_state  # noqa: E402
from sherefox_ref.v2.resolve import debate_start_events, resolve_round  # noqa: E402

UI = "d1sdebate"
VERSION = "staged_debate"
CH = load_chapter("d01s")
BOT_SEED = 5
BOT_DEBATE_SEED = CV.ui_debate_seed(BOT_SEED)
# ui/boards/project/D1sDebate.dc.html (1280x720; the sheet at 0, 0)
ACT_XY = {1: (80, 664), 2: (222, 664), 3: (358, 664), 4: (507, 664), 5: (418, 664), 6: (608, 664), 7: (418, 664)}
GUARD_XY = (648, 664)
LOCK_XY = (1190, 664)
SKIP_XY = gd.SKIP_XY          # #hit during the playback
CARD_XY = {1: (300, 420), 2: (640, 420), 3: (980, 420)}     # #ent-1..3 (ent_choose)
ASK_XY = (1180, 327)          # #btn-ask (問亞瑟的意見, while choosing; 16.14)
ASK_HOLD = 30                 # the advice stays on screen this long before the lock (review screenshots)
RES_BACK_XY = (640, 554)      # #res-back on #res-card
EV_X = 138
CLAIM_X = 415
ADV_GAP = gd.ADV_GAP          # between clicks on text steps (gen_d1_play: a cut-in alone is at most 102 ticks)
CHOOSE_GAP = 60               # the last step before the cards -> the click on a card
ROUND_TAIL = gd.ROUND_TAIL
# check_d1s_play check_wait: route 1's round 1 is left alone this long after its lock
WAIT_ROUTE, WAIT_ROUND, WAIT_TICKS = "1", 1, 16 * 60
# the oracle's switch (docs/debate-drama-v2.md §4): the screen plays the claim-level scenes (tools/gen_debui_v2.py)
CLAIM_SCENES = True
# coverage routes (ref/tests/drama_sim.py debates: player, carry set, seed), greedy cover of the scenes the eight
# routes and the bot run leave: c1 act1_03A_callback, deflect_opp, final_08B; c2 act1_land_12A, final_09A,
# final_land_10B; c3 final_cut_10A; c4 final_cut_10B; c5 act1_cut_12A
COVER = {"c1": ("seeker", "min", 19), "c2": ("seeker", "liars", 1), "c3": ("bot", "liars", 3),
         "c4": ("random", "clock", 7), "c5": ("seeker", "liars", 11)}
ROUTES = tuple(RA.ROUTES) + tuple(COVER)


def table_y(i: int) -> int:
    return 207 + 18 * i


def bag_y(n_table: int, j: int) -> int:
    return 227 + 18 * max(n_table, 1) + 18 * j


def claim_y(j: int) -> int:
    return 208 + 56 * j                                    # #cls rows 52 + 4 gap


def chain_xy(k: int) -> tuple[int, int]:
    return gd.chain_xy(k)


def ev_of(s, cid: str) -> str:
    if K.is_catch(cid):
        return "CATCH"
    return s.ch.claims[cid].evidence or "NOEV"


def picker(s) -> tuple[list[str], list[str], dict[str, list[str]]]:
    """The staged picker as the screen shows it: the table group, the bag group (d1sBag), each evidence's claims (the
    claim list's, then the void ones), in d1sClaimList / d1sClaimVoid order (gen_debui_v2 staged_ev_lists)."""
    _, bag = CV.table_bag(s)
    order: list[str] = []
    claims: dict[str, list[str]] = {}
    for cid in [v.id for v in K.claim_list(s)] + list(K.void_rows(s)):
        ev = ev_of(s, cid)
        if ev not in order:
            order.append(ev)
        claims.setdefault(ev, []).append(cid)
    return [e for e in order if e not in bag], [e for e in order if e in bag], claims


def waits(st) -> bool:
    """A playback step that waits for the advance click: every shown step (no title cards since 16.14)."""
    return True


def shown(st) -> bool:
    """A step the screen shows: not a right pick's marker (ref lines.staged_opening: it shows nothing)."""
    return not (st.kind == "pick" and not st.sys)


class Rec(gd.Rec):
    def steps(self, steps: list, key: str) -> None:
        """One click per shown step (marks `key`: the click ticks)."""
        for st in steps:
            if shown(st) and waits(st):
                self.click(UI, SKIP_XY, ADV_GAP)
                self.marks.setdefault(key, []).append(self.t)

    def staged_round(self, s, pa, n: int, steps: list, gap_hold: int = 0) -> None:
        act = gd.PA_ACT[pa.kind]
        self.click(UI, ACT_XY[act], 12)
        if pa.claim is not None:
            table, bag, claims = picker(s)
            claim = f"CATCH:{s.catch_card}" if pa.claim == "CATCH" else pa.claim
            ev = ev_of(s, claim)
            other = next((e for e in bag if e != ev and claims.get(e)), None)
            if act in (1, 2, 3) and other is not None:     # the warning of another bag claim first (check_d1s_play)
                self.click(UI, (EV_X, bag_y(len(table), bag.index(other))))
                self.click(UI, (CLAIM_X, claim_y(0)))
                self.marks[f"warnB{n}"] = self.t + 4
                self.marks[f"warnBclaim{n}"] = claims[other][0]
            xy = (EV_X, table_y(table.index(ev))) if ev in table else (EV_X, bag_y(len(table), bag.index(ev)))
            self.click(UI, xy)
            self.marks[f"evpick{n}"] = self.t + 4     # the private view preselects its claim here (check_d1s_play)
            self.click(UI, (CLAIM_X, claim_y(claims[ev].index(claim))))
        chain = [nd.card for nd in s.opp_chain]
        if pa.target in chain:
            self.click(UI, chain_xy(chain.index(pa.target)))
        if pa.guard:
            self.click(UI, GUARD_XY)
        self.marks[f"chosen{n}"] = self.t + 4
        self.click(UI, ASK_XY)              # Arthur's advice (not an engine input): check_d1s_play reads it here
        self.marks[f"advice{n}"] = self.t + 4
        self.click(UI, LOCK_XY, ASK_HOLD)
        self.marks[f"lock{n}"] = self.t
        self.t += gap_hold
        self.steps(steps, f"adv{n}")
        self.marks[f"done{n}"] = self.t + 1      # the round's last click (the lines after the debate follow at once)
        self.t += ROUND_TAIL


def entry_picks(result: str, seed: int) -> list[str]:
    return CV.entry_run(CH, result, random.Random(seed))[0]


def staged_play(rec: Rec, loadout, entry: str, picks: list[str], rounds: list, holds: dict | None = None,
                stray: bool = False) -> dict:
    """The whole staged debate from the title (the oracle's steps drive the clicks); returns the oracle's parts."""
    gd.choose(rec, VERSION, 40)
    rec.marks["begin"] = rec.t
    rec.t += 20
    memo = LN.Memo(claim_scenes=CLAIM_SCENES)
    s0 = initial_state(loadout, CH, entry)
    opening, result = LN.staged_opening(CH, picks, debate_start_events(s0), memo)
    if result != entry:
        raise SystemExit(f"the picks {picks} end {result}, not {entry}")
    # the opening: one click per waiting step; a pick is a click on her card, then the click on her line
    pk = 0
    extra = 0
    seg: list = []
    for st in opening:
        if st.kind == "pick":
            rec.steps(seg, "adv0")
            seg = []
            if stray and pk == 0:        # the advance input while the cards are offered does nothing
                rec.click(UI, SKIP_XY, CHOOSE_GAP)
                rec.marks["stray"] = rec.t
            rec.click(UI, CARD_XY[int(dict(st.args)["card"].rsplit("_", 1)[1])], CHOOSE_GAP + extra)
            rec.marks.setdefault("picks", []).append(rec.t)
            pk += 1
        seg.append(st)
    rec.steps(seg, "adv0")
    rec.t += 60
    tells = []
    for n, (s, pa, oa) in enumerate(rounds, start=1):
        # the host's line when the stage's last round begins (stage_last_round), after the playback before it
        press = LN.press_steps(s, memo)
        if press:
            rec.steps(press, f"adv{n - 1}")
            rec.t += ROUND_TAIL
        s2, ev = resolve_round(s, pa, oa)
        steps = LN.round_steps(s, pa, oa, ev, s2, memo)
        rec.staged_round(s, pa, n, steps, (holds or {}).get(n, 0))
    rec.marks["end"] = rec.marks[f"done{len(rounds)}"] if rounds else rec.t
    final = resolve_round(*rounds[-1])[0] if rounds else s0
    outro = LN.staged_outro(final.outcome, memo) if final.outcome else []
    rec.steps(outro, "outro")
    rec.t += 90
    rec.marks["result"] = rec.t
    rec.t += 30
    rec.click(UI, RES_BACK_XY, 0)
    rec.marks["back"] = rec.t
    rec.t += 40
    return {"opening": opening, "outro": outro, "entry": result}


def loadout(route: str):
    return DS.CARRY[COVER[route][1]] if route in COVER else RA.ROUTES[route].loadout


def entry_of(route: str) -> str:
    return DS.entry_result(DS.picks_for(COVER[route][2])) if route in COVER else RA.ROUTES[route].entry


def route_picks(route: str) -> list[str]:
    return list(DS.picks_for(COVER[route][2])) if route in COVER else entry_picks(entry_of(route), ENTRY_SEED[route])


def forced(route: str) -> list:
    if route in COVER:
        player, carry, seed = COVER[route]
        return DS.debate(carry, seed, player)[2]
    rt = RA.ROUTES[route]
    s = initial_state(rt.loadout, CH, rt.entry)
    out = []
    for item in rt.rounds:
        pa, oa = item[0], item[1]
        if s.outcome:
            break
        out.append((s, pa, oa))
        s, _ = resolve_round(s, pa, oa)
    return out


def harness_dir(route: str) -> Path:
    return TESTS / f"d1splay_harness{route}"


def build_harness(route: str) -> None:
    """tests/d1splay_harness<route>/: a copy of the game with one more flow (d1stest, before the staged engine) that
    writes the route's pinned opponent move of the round into d1sOppAct / d1sOppCard, and writes the route's loadout
    20 ms after the click on the version row staged_debate (the debate starts after the entry exchange)."""
    out = harness_dir(route)
    for sub in ("flows", "data", "strings", "ui", "audio"):
        shutil.rmtree(out / sub, ignore_errors=True)
    out.mkdir(exist_ok=True)
    for sub in ("flows", "data", "strings", "audio"):
        shutil.copytree(ROOT / sub, out / sub)
    shutil.copytree(ROOT / "ui" / "bundle", out / "ui" / "bundle")
    game = json.loads((ROOT / "game.json").read_text(encoding="utf-8"))
    lo = loadout(route)
    nodes = [{"id": "late", "type": "timer", "params": {"interval": 0.02, "autostart": False, "repeat": False}},
             {"id": "isDev", "type": "compare", "params": {"op": "eq"}},
             {"id": "devIdx", "type": "constant", "params": {"value": gp.VERSIONS.index(VERSION)}},
             {"id": "devGo", "type": "state", "params": {"initial": "a", "states": ["a", "b"], "transitions": [
                 {"from": "a", "on": "go", "to": "b"}, {"from": "b", "on": "go", "to": "a"}]}}]
    edges = [{"from": "ui#title.version", "to": "isDev.a"}, {"from": "devIdx.out", "to": "isDev.b"},
             {"from": "isDev.out", "to": "devGo.guard"}, {"from": "ui#title.version.emitted", "to": "devGo.go"},
             {"from": "devGo.changed", "to": "late.start"}]
    rows = [{"id": str(n), "act": oa.kind.value, "card": oa.card or ""}
            for n, (_, _, oa) in enumerate(forced(route), start=1)]
    (out / "data" / "flow" / "d1stest.json").write_text(
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8", newline="\n")
    game["tables"]["d1stest"] = "data/flow/d1stest.json"
    nodes += [
        {"id": "rnd", "type": "toString", "params": {"decimals": 0}},
        {"id": "row", "type": "atrium.table.find", "params": {"table": "d1stest", "column": "id"}},
        {"id": "act", "type": "atrium.table.get", "params": {"table": "d1stest", "column": "act", "type": "string"}},
        {"id": "card", "type": "atrium.table.get", "params": {"table": "d1stest", "column": "card", "type": "string"}},
    ]
    edges += [
        {"from": "world.d1sRound", "to": "rnd.in"}, {"from": "rnd.out", "to": "row.value"},
        {"from": "row.row", "to": "act.row"}, {"from": "row.row", "to": "card.row"},
        {"from": "act.value", "to": "world.d1sOppAct"}, {"from": "card.value", "to": "world.d1sOppCard"},
    ]
    for i, (e, c) in enumerate(sorted(priv_views(route).items())):      # the private views (route 1)
        nodes += [{"id": f"pvK{i}", "type": "constant", "params": {"value": e}},
                  {"id": f"pvV{i}", "type": "constant", "params": {"value": c}},
                  {"id": f"pvSet{i}", "type": "atrium.map.set", "params": {"name": "d1PrivNote"}}]
        edges += [{"from": f"pvK{i}.out", "to": f"pvSet{i}.key"}, {"from": f"pvV{i}.out", "to": f"pvSet{i}.value"},
                  {"from": "world.d1sStart", "to": f"pvSet{i}.trigger"}]
    for coll, items in (("d1sCarry", lo.carried), ("d1sAppraised", lo.appraisals), ("d1sNotes", lo.notes)):
        nodes.append({"id": f"k_{coll}", "type": "constant", "params": {"value": ",".join(items)}})
        nodes.append({"id": f"clr_{coll}", "type": "atrium.coll.clear", "params": {"name": coll}})
        nodes.append({"id": f"add_{coll}", "type": "atrium.coll.addAll", "params": {"name": coll, "separator": ","}})
        edges.append({"from": "late.tick", "to": f"clr_{coll}.trigger"})
        edges.append({"from": f"k_{coll}.out", "to": f"add_{coll}.text"})
        edges.append({"from": "late.tick", "to": f"add_{coll}.trigger"})
    (out / "flows" / "d1stest.xtflow").write_text(json.dumps({"version": 1, "nodes": nodes, "edges": edges},
                                                             indent=1) + "\n", encoding="utf-8", newline="\n")
    flows = game["flows"]
    flows.insert(flows.index("flows/d01s_debate_engine.xtflow"), "flows/d1stest.xtflow")
    (out / "game.json").write_text(json.dumps(game, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                   newline="\n")


def priv_views(route: str) -> dict[str, str]:
    """Private views (d1PrivNote: evidence -> claim, as the investigation's evidence list writes them) the harness of
    route 1 writes when the debate starts (d1sStart, after the debate-only row cleared them): for each evidence the
    route argues with, the first claim it uses with it (so the picker preselects it, docs/flows.md §4.16). Other
    routes: none (nothing is preselected)."""
    if route != "1":
        return {}
    out: dict[str, str] = {}
    for s, pa, _ in forced(route):
        if pa.claim and pa.claim != "CATCH":
            out.setdefault(ev_of(s, pa.claim), pa.claim)
    return {e: c for e, c in out.items() if e != "NOEV"}


# the entry of each route: its result, the Python seed of the picks (check_debate_v2.entry_run)
ENTRY_SEED = {r: 100 + i for i, r in enumerate(ROUTES)}


def bot_rounds() -> tuple[list, list]:
    """The seeded bot run (check_debate_v2.staged_play_debate on the UI's debate seed): (rounds, tells)."""
    d = CV.staged_play_debate("bot", RA.ROUTES["1"].loadout, BOT_DEBATE_SEED, "won")
    from sherefox_ref.v2.policy import RngChooser, decide
    from sherefox_ref.v2.rng import DebateRng
    chs = RngChooser(DebateRng(BOT_DEBATE_SEED))
    out = []
    for pa, _, s, s2, ev, _ in d.steps:
        oa = decide(s, chs).action
        if resolve_round(s, pa, oa) != (s2, ev):
            raise SystemExit("bot_rounds: the replay differs from check_debate_v2.staged_play_debate")
        out.append((s, pa, oa))
    return out


def main() -> int:
    ticks: dict = {}
    for route in ROUTES:
        build_harness(route)
    for route in ROUTES:
        r = Rec(f"tests/d1splay_harness{route}")
        staged_play(r, loadout(route), entry_of(route), route_picks(route), forced(route),
                    holds={WAIT_ROUND: WAIT_TICKS} if route == WAIT_ROUTE else None, stray=route == "1")
        name = f"d1s_route{route}"
        ticks[name] = r.write(name, 60)
        ticks[name + "_marks"] = r.marks
        ticks[name + "_entry"] = route_picks(route)
    # a second debate in the same run (its first ticks)
    rt = RA.ROUTES["1"]
    r = Rec("tests/d1splay_harness1")
    staged_play(r, rt.loadout, rt.entry, entry_picks(rt.entry, ENTRY_SEED["1"]), forced("1"))
    first = dict(r.marks)
    r.marks = {}
    gd.choose(r, VERSION, 40)
    r.marks["again_begin"] = r.t
    r.t += 400
    r.marks = {**{f"first_{k}": v for k, v in first.items()}, **r.marks}
    ticks["d1s_twice"] = r.write("d1s_twice", 60)
    ticks["d1s_twice_marks"] = r.marks
    # the seeded bot run with the real opponent AI
    rounds = bot_rounds()
    r = Rec(".", BOT_SEED)
    picks = entry_picks("won", 7)
    staged_play(r, rt.loadout, "won", picks, rounds)
    ticks["d1s_bot"] = r.write("d1s_bot", 60)
    ticks["d1s_bot_marks"] = r.marks
    ticks["d1s_bot_entry"] = picks
    (TESTS / "d1s_ticks.json").write_text(json.dumps(ticks, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
