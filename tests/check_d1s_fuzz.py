# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""UI fuzz of the staged debate (chapter 103, key D01S; docs/flows.md §4.16, docs/debate-drama-v2.md, tests/README.md).

The engine does not reject an illegal command (docs/debate-engine-v2.md §4), so the d1sdebate screen must offer
exactly the legal choices. The scripted tests (tests/check_d1s_play.py, tests/check_d1s_chapter_bot.py) only cover
their own routes; this one plays whole staged debates by clicking at random among what the oracle says is legal, as
tests/check_d1_fuzz.py does for chapter 101's screen, and checks the screen against the oracle after every click.

How it knows what to click. A recording cannot branch on the screen, so the oracle (ref/src/sherefox_ref/v2) is
stepped alongside while the recording is written: the entry exchange's picks are drawn at random (wrong ones
included; ref entry), Cedric's moves are ref policy.decide on the debate seed the screen draws from the run's rng
(check_debate_v2.ui_debate_seed; nothing pinned, his real AI plays), and before each round ref legal.legal_moves says
what the player may do. Per seed a "skill" sets how often the committed move is ref play.bot's instead of a uniform
draw among the legal moves (random play loses most debates; breaks and wins come from the skilled seeds).

Each seed starts at the title, chooses the version row `staged_debate` (debate only, the fixed carry set: ref
routes_acts route 1) on the game itself (loadout F), or the same row through tests/d1sfuzz_harnessP (loadout P: the
oracle's `psych` carry set written by gen_d1s_play.build_harness, the opponent left to the AI; removed at the end),
and plays from S07 L001 through the entry exchange (a click per shown step, a click or key 1-3 on a card, the advance
input and key 4 while the cards are offered must do nothing) to the result overlay and its 回到標題. Per round:

- around it, at random: the public record opened and closed (button or R; R or 關閉: the open panel covers the
  button on this board), the settings
  overlay (F1 / Esc; closed with Esc, Backspace or the dimmed screen) with the language switched in it (round 2 on);
- the controls: it wanders first (other actions, evidence from the table and from the bag, so the yellow "will be
  noted" and red "this round is wasted" warnings show and are then left, claims, targets, cover on and off, greyed-out
  items and keys that must do nothing), presses 問亞瑟的意見 (button or key A) at random moments, then commits to a
  legal move (sometimes one whose warning is up: the warning confirmed) and locks (button or Enter);
- the playback (claim scenes, the round-start scenes stage_last_round / van_near / van_here, cut-ins, the lines after
  the debate) clicked fast, anywhere for the first half of the steps, a few clicks on ui#cutin.

What it asserts, reading the port trace afterwards (each failure names the seed, round, tick and item):
- after every click: the enabled set equals the oracle's legal set both ways (the action buttons: mode,
  can_dismantle; every evidence row of the table and the bag; every claim row's `ok` for the chosen action; target
  chips; guard_ok; can_lock; need_target; picker_on); the selection (act, the rows' `sel`, guard_armed) is what the
  clicks made, a click on a greyed-out item changed nothing; the claim rows' labels, sophistry and tags; the preview,
  the red crack's cost, the description; the pre-lock warning (check_d1s_play.warning, ref known.source_of); Arthur's
  advice after an ask (check_d1s_play.advice_text = ref lines.advice, in his slot), the tell's lines before it;
- when a round is shown: the topic header, thesis and notebook (check_d1s_play.header), the break-ready banner, both
  credibilities as whole numbers, both chains with their labels, the tell, the cover count and record cracks;
- every playback step against the oracle (check_d1s_play.check_steps: round_steps with the claim scenes on, the next
  round's press_steps, the outro after the last), every round's cut-ins and floating numbers (check_d1s_play
  floats_want / floats_shown); the entry's opening steps;
- the result overlay (title, grade, rounds, one row per topic) and 回到標題 back to the title;
- rule 16.14: the removed ports (check_d1s_play.REMOVED_PORTS) never exist in the trace, no string port of d1sdebate /
  cutin matches check_d1s_play.STAGE_WORDS or the stage / round counter patterns (STAGE_RE, the removed counters'
  templates); a design line that matches is reported, not failed;
- a debate that does not end, a state where nothing is enabled, a run that stops progressing (a round not shown when
  its choice starts), anything on stderr (any `warning: script:` line included) fail.

Usage (from the project root):
    uv run tests/check_d1s_fuzz.py                 the default seeds (DEFAULT; between them every situation is reached)
    uv run tests/check_d1s_fuzz.py --seeds N       seeds 1..N, loadouts F and P in turn
    uv run tests/check_d1s_fuzz.py --only P:17     one debate (loadout:seed)
    uv run tests/check_d1s_fuzz.py --plan N        oracle only: the situations seeds 1..N reach per loadout
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
sys.path.insert(0, str(ROOT / "ref" / "tests"))
import check_d1s_play as cs  # noqa: E402
import check_d1_fuzz as F  # noqa: E402
import check_d1_m3 as M3  # noqa: E402
import check_d1_play as D1  # noqa: E402
import check_playthrough as cp  # noqa: E402
import drama_sim as DSIM  # noqa: E402
import gen_d1_play as gd  # noqa: E402
import gen_d1s_play as G  # noqa: E402
import gen_playthrough as gp  # noqa: E402
from sherefox_ref.v2 import entry as EN  # noqa: E402
from sherefox_ref.v2 import known as K  # noqa: E402
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2 import play as PL  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2.legal import is_legal, legal_moves  # noqa: E402
from sherefox_ref.v2.model import CATCH, PA, Clarity, PlayerAction, initial_state  # noqa: E402
from sherefox_ref.v2.policy import RngChooser, decide  # noqa: E402
from sherefox_ref.v2.resolve import debate_start_events, resolve_round  # noqa: E402
from sherefox_ref.v2.rng import DebateRng  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import EXE, XTFRAME, compile_game  # noqa: E402

UI = G.UI
S = cs.S
CH = G.CH
sk = cs.sk
LOADOUTS = {"F": RA.ROUTES["1"].loadout,       # the staged_debate row's fixed carry set (docs/flows.md §4.16)
            "P": DSIM.CARRY["psych"]}          # a second carry set through gen_d1s_play.build_harness
# (loadout, seed): picked by greedy cover of --plan 96 so that between them the default run reaches every situation of
# SITUATIONS and every grade of a win (the summary fails a default run that misses one; a change to the planner's
# draws reshuffles them: pick again): F79 a break and a grade 1 win after both police-van scenes, noted / recalled;
# P86 a timeout won (grade 4); P67 the entry lost and a grade 3 win; F29 a grade 2 win; P48 his reverse break and her
# last card in the §7.5 round (failed), F39 the §7.5 round given up (--plan finds 12 such seeds in 600); of seeds
# 1-20, F13 a timeout lost, F1 a grade 4 win, the others mostly losses (random play loses most debates)
CURATED = [("F", 79), ("P", 86), ("P", 67), ("F", 29), ("P", 48), ("F", 39)]
DEFAULT_CYCLE = 20
# Seeds left out of the default run while the screen and the oracle disagree on an open question (none now: the
# credibilities of SYS_D01_CLASH / SYS_D01_SLIP_NODMG that kept P:8, P:26, P:28, P:36, F:55, F:57, P:70, P:84, F:89,
# P:94 out were the oracle's, fixed in ref lines.gauges_at: a line shows them as they are at its record)
EXCLUDED: set = set()
SITUATIONS = ("entry won", "entry lost", "stage 1 won", "stage 1 lost", "stage 2 won", "stage 2 lost",
              "noted", "noted cancelled", "recalled", "wasted", "wasted cancelled", "break", "win", "loss",
              "timeout", "van 4 left", "van last", "stage last round", "claim scene", "ask in a stage",
              "ask in the final", "endgame", "§7.5 round")
GRADES = ("win grade 1", "win grade 2", "win grade 3", "win grade 4")    # every grade a win can have

ACT, KIND, CLAIM_ACTS, UI_ACTS, OPP_CODE = F.ACT, F.KIND, F.CLAIM_ACTS, F.UI_ACTS, F.OPP_CODE
K_NUM, K_V, K_R, K_ENTER = F.K_NUM, F.K_V, F.K_R, F.K_ENTER
K_A = 4                                # XtKey.A
REC_BTN = (899, 290)                   # D1sDebate #btn-record (824..974 x 274..306)
REC_CLOSE = F.REC_CLOSE                # #rec-close (940..1060 x 74..106)
GAP, OBS, SKIP_GAP, TAIL = F.GAP, F.OBS, F.SKIP_GAP, F.TAIL
SHOWN_WAIT = 70                        # the last opening click -> round 1 shown
MAX_ROUNDS = 40
WORKERS = 4                            # at most four game processes at a time (machine memory)
CARD = {r["id"]: r for r in json.loads((ROOT / "data" / "flow" / "d1suiCard.json").read_text(encoding="utf-8"))}
KEYS = LN.staged_keys()

# 16.14: what the staged screen never shows (besides check_d1s_play.STAGE_WORDS): a stage's number in either language
# and round counters "n of m"; plus the removed counters' own templates (UI_V2_ROUND, UI_V2_SEG_ROUND, UI_V2_SEG_SCORE)
STAGE_RE = re.compile(r"第\s*[0-9０-９一二三四五六七八九十]+\s*[段幕]|\b(?:Stage|Act|Part)\s+\d+|"
                      r"\b(?:Round|Rounds?)\s+\d+\s*(?:of|/)\s*\d+|\d+\s*[／/]\s*\d+\s*(?:回合|段)|"
                      r"第\s*\d+\s*回合\s*[／/]")


def counter_res() -> list:
    out = []
    for lang in ("zh-TW", "en"):
        for k in ("UI_V2_ROUND", "UI_V2_SEG_ROUND", "UI_V2_SEG_SCORE"):
            tpl = S[lang].get(k)
            if tpl:
                rx = "".join(r"\d+" if re.fullmatch(r"\{\w+\}", p) else re.escape(p)
                             for p in re.split(r"(\{\w+\})", tpl))
                out.append(re.compile(rx))
    return out


def harness(lo: str) -> str:
    return "." if lo == "F" else f"tests/d1sfuzz_harness{lo}"


def build_harness(lo: str) -> None:
    """tests/d1sfuzz_harness<lo>: gen_d1s_play.build_harness with the carry set LOADOUTS[lo], no private views and no
    pinned opponent (every round's d1sOppAct row empty: the engine's AI decides)."""
    keep = G.harness_dir, G.loadout, G.forced, G.priv_views
    G.harness_dir = lambda route: ROOT / harness(lo)
    G.loadout = lambda route: LOADOUTS[lo]
    G.forced = lambda route: []
    G.priv_views = lambda route: {}
    try:
        G.build_harness(lo)
    finally:
        G.harness_dir, G.loadout, G.forced, G.priv_views = keep
    rows = [{"id": str(n), "act": "", "card": ""} for n in range(1, MAX_ROUNDS + 2)]
    (ROOT / harness(lo) / "data" / "flow" / "d1stest.json").write_text(
        "[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n", encoding="utf-8", newline="\n")


def cycle(n: int) -> list[tuple[str, int]]:
    return [("FP"[(i - 1) % 2], i) for i in range(1, n + 1)]


def default_jobs() -> list:
    return CURATED + [j for j in cycle(DEFAULT_CYCLE) if j not in CURATED and j not in EXCLUDED]


# ------------------------------------------------------------------------------------------------ the plan (oracle)

class Ref(F.Ref):
    """What the oracle allows in a staged state, projected onto the d1sdebate controls (gen_d1s_play.picker: the
    table's evidence, then the bag's; each evidence's claims, the void ones after the others)."""

    def __init__(self, s) -> None:
        self.s = s
        self.legal = legal_moves(s)
        self.mode = 3 if s.outcome else 2 if s.player_locked else 1 if s.endgame else 0
        self.acts = {ACT[m.kind] for m in self.legal}
        self.table, self.bag, self.cl = G.picker(s) if not s.outcome else ([], [], {})
        self.void = K.void_rows(s) if not s.outcome else []
        self.evs = self.table + self.bag
        self.chips = self.evs
        # the evidence an action click selects when none is (gen_debui_v2 ev0: the first of the claim list's)
        order = [G.ev_of(s, c) for c in [v.id for v in K.claim_list(s)] + list(self.void)] if not s.outcome else []
        self.ev0 = order[0] if order else ""
        self.chain = [n.card for n in s.opp_chain]
        self.guard = any(m.guard for m in self.legal)

    def claims(self, ev: str) -> list[str]:
        return [c for c in self.cl.get(ev, []) if c not in self.void]

    def rows(self, ev: str) -> list[str]:
        return list(self.cl.get(ev, []))

    def ev_xy(self, e: str) -> tuple[int, int]:
        if e in self.table:
            return G.EV_X, G.table_y(self.table.index(e))
        return G.EV_X, G.bag_y(len(self.table), self.bag.index(e))


def source(s, act: int, claim: str) -> str:
    """ref known.source_of of the command the selection would send (warnings: argue / cut / dismantle)."""
    if act not in (1, 2, 3) or not claim:
        return ""
    return K.source_of(s, PlayerAction({1: PA.ARGUE, 2: PA.INTERCEPT, 3: PA.DISMANTLE}[act], claim))


class Rec(G.Rec):
    def key(self, ui: str, code: int, wait: int) -> None:
        self.t += wait
        self.lines.append(json.dumps({"t": self.t, "u": gp.key(ui, code)}))


@dataclass
class Obs:
    t: int
    n: int
    what: str
    s: object
    sel: F.Sel
    shown: bool = False
    lang: str = "zh-TW"
    tell: object = None
    hint: tuple = ()
    asked: bool = False
    final: bool = False       # the result overlay


@dataclass
class Plan:
    lo: str
    seed: int
    rec: Rec
    lang0: str
    skill: float = 0.0
    picks: list = field(default_factory=list)
    entry: str = ""
    opening: list = field(default_factory=list)
    rounds: list = field(default_factory=list)     # (state before, player action, his action, events, want, s2)
    obs: list = field(default_factory=list)
    langs: list = field(default_factory=list)
    final: object = None
    situations: set = field(default_factory=set)
    stats: dict = field(default_factory=dict)
    cutin_clicks: list = field(default_factory=list)
    card_clicks: list = field(default_factory=list)   # (tick of a click on a card, whether a stray input preceded)
    strays: list = field(default_factory=list)

    def lang_at(self, t: int) -> str:
        lang = self.lang0
        for tt, lg in self.langs:
            if tt <= t:
                lang = lg
        return lang


def norm(s, pa: PlayerAction) -> PlayerAction:
    if pa.claim == CATCH and s.catch_card is not None:
        return PlayerAction(pa.kind, f"{CATCH}:{s.catch_card}", pa.target, pa.guard)
    return pa


def round_situations(s, pa, ev, s2, press: list, steps: list) -> set[str]:
    out = set()
    kinds = [e["kind"] for e in ev]
    for e in ev:
        if e["kind"] == "stage_end" and e["stage"] in (1, 2):
            out.add(f"stage {e['stage']} {'won' if e['won'] else 'lost'}")
    if "claim_noted" in kinds:
        out.add("noted")
    if "claim_blocked" in kinds:
        out.add("wasted")
    if "recall_land" in kinds or "recall_void" in kinds:
        out.add("recalled")
    if "ronpa" in kinds:
        out.add("break")
    if s.endgame is not None:
        out.add("endgame")
    if s.player_locked:
        out.add("§7.5 round")
    if any(st.kind == "scene" for st in steps):
        out.add("claim scene")
    if press:
        out.add({"rounds_left_4": "van 4 left", "rounds_left_1": "van last",
                 "stage_last_round": "stage last round"}[LN.round_start_event(s2)])
    if s2.outcome:
        out.add(s2.outcome)
        if s2.end_reason == "round_limit":
            out.add("timeout")
        if s2.outcome == "win":
            out.add(f"win grade {s2.grade}")
    return out


def plan(lo: str, seed: int) -> Plan:
    """Write the recording of one fuzz debate (loadout `lo`, run seed `seed`) and what the screen must show."""
    py = random.Random(seed * 7919 + ord(lo))
    rec = Rec(harness(lo), seed)
    p = Plan(lo, seed, rec, py.choice(["zh-TW", "en"]))
    p.skill = py.choice((0.0, 0.4, 0.75, 0.95))
    p_wrong = py.choice((0.0, 0.25, 0.5))
    p.stats = {"probes": 0, "keys": 0, "record": 0, "settings": 0, "lang": 0, "ask": 0, "warn shown": 0,
               "clicks": 0}
    lang = p.lang0
    # ---- the entry exchange (ref entry): a random card per reason, wrong with probability p_wrong
    ent = CH.acts.entry
    es, _ = EN.start(CH)
    while es.result is None:
        right = ent.reasons[es.reason][1]
        card = py.choice([c for c in ent.cards if c != right]) if py.random() < p_wrong else right
        es, _ = EN.answer(CH, es, card)
        p.picks.append(card)
    p.entry = es.result
    p.situations.add(f"entry {es.result}")
    memo = LN.Memo(claim_scenes=G.CLAIM_SCENES)
    s = initial_state(LOADOUTS[lo], CH, p.entry)
    opening, res = LN.staged_opening(CH, p.picks, debate_start_events(s), memo)
    if res != p.entry:
        raise SystemExit(f"plan {lo}:{seed}: the picks {p.picks} end {res}, not {p.entry}")
    p.opening = opening + LN.press_steps(s, memo)
    gd.choose(rec, G.VERSION, 40)
    rec.marks["begin"] = rec.t
    rec.t += 20
    seg: list = []
    for st in opening:
        if st.kind == "pick":
            rec.steps(seg, "adv0")
            seg = []
            stray = py.random() < 0.4
            if stray:                    # the advance input (or key 4) while the cards are offered does nothing
                if py.random() < 0.5:
                    rec.click(UI, G.SKIP_XY, G.CHOOSE_GAP)
                else:
                    rec.key(UI, K_NUM[4], G.CHOOSE_GAP)
                p.strays.append(rec.t)
            i = int(dict(st.args)["card"].rsplit("_", 1)[1])
            if py.random() < 0.4:
                p.stats["keys"] += 1
                rec.key(UI, K_NUM[i], G.CHOOSE_GAP)
            else:
                rec.click(UI, G.CARD_XY[i], G.CHOOSE_GAP)
            p.card_clicks.append(rec.t)
        seg.append(st)
    rec.steps(seg, "adv0")
    rec.steps(p.opening[len(opening):], "adv0")      # the round-start scene before round 1, if any
    rec.t += SHOWN_WAIT - 2

    chooser = RngChooser(DebateRng(G.CV.ui_debate_seed(seed)))
    n = 0
    while not s.outcome:
        n += 1
        if n > MAX_ROUNDS:
            raise SystemExit(f"plan {lo}:{seed}: the debate did not end by round {MAX_ROUNDS}")
        d = decide(s, chooser)
        hint = tuple(LN.tell_lines(s, d.tell, memo, KEYS))
        r = Ref(s)
        if not r.legal:
            raise SystemExit(f"plan {lo}:{seed} R{n}: the oracle has no legal move")
        sel = F.Sel()
        st8 = {"asked": False, "warned": set()}

        def observe(what: str, shown: bool = False) -> None:
            t = rec.t + OBS
            p.obs.append(Obs(t, n, what, s, replace(sel), shown, p.lang_at(t), d.tell, hint, st8["asked"]))
            w = source(s, sel.act, sel.claim)
            if w in ("noted", "blocked_noted", "blocked_past"):
                st8["warned"].add((w, sel.act, sel.claim))
                p.stats["warn shown"] += 1

        def wait() -> int:
            return py.randint(*GAP)

        rec.t += 2
        observe("round shown", True)
        rec.t += 6
        # -- the surroundings: the public record, the settings overlay (and the language in it)
        if py.random() < 0.2:
            p.stats["record"] += 1
            if py.random() < 0.5:
                rec.click(UI, REC_BTN, wait())
            else:
                rec.key(UI, K_R, wait())
            rec.t += 20
            # closed with 關閉 or R (the open panel covers its button on this board: a click there hits the panel)
            if py.random() < 0.5:
                rec.click(UI, REC_CLOSE, wait())
            else:
                rec.key(UI, K_R, wait())
            rec.t += 10
            observe("public record closed")
        if py.random() < 0.2:
            p.stats["settings"] += 1
            rec.key(UI, py.choice([gp.KEY_F1, gp.KEY_ESC]), wait())
            rec.t += gp.SETTLE
            if n > 1 and py.random() < 0.6:
                p.stats["lang"] += 1
                lang = "en" if lang == "zh-TW" else "zh-TW"
                rec.click("settings", gp.SET_LANG[1 if lang == "en" else 0], 0)
                p.langs.append((rec.t, lang))
                rec.t += gp.GAP
            how = py.randrange(3)
            if how == 0:
                rec.key("settings", gp.KEY_ESC, wait())
            elif how == 1:
                rec.key("settings", gp.KEY_BACKSPACE, wait())
            else:
                rec.click("settings", gp.SET_SCRIM, wait())
            rec.t += gp.SETTLE
            observe("settings closed")

        # -- the controls
        def do_act(a: int, key: bool = False) -> None:
            ok = a in r.acts
            if key:
                p.stats["keys"] += 1
                rec.key(UI, K_NUM[a], wait())
            else:
                rec.click(UI, G.ACT_XY[a], wait())
            if ok:
                sel.act, sel.claim, sel.target = a, "", ""
                if not sel.ev:
                    sel.ev = r.ev0
            observe(f"{'key' if key else 'click'} act {a}" + ("" if ok else " (greyed out)"))

        def do_ev(e: str) -> None:
            rec.click(UI, r.ev_xy(e), wait())
            sel.ev, sel.claim = e, ""
            observe(f"evidence {e}" + (" (bag)" if e in r.bag else ""))

        def do_claim(c: str) -> None:
            rec.click(UI, (G.CLAIM_X, G.claim_y(r.rows(sel.ev).index(c))), wait())
            ok = sel.act in CLAIM_ACTS and r.claim_ok(sel.act, c)
            if ok:
                sel.claim = c
            observe(f"claim {c}" + ("" if ok else " (greyed out)"))

        def do_target(t: str) -> None:
            rec.click(UI, G.chain_xy(r.chain.index(t)), wait())
            ok = sel.act in (3, 7) and r.target_ok(sel.act, t)
            if ok:
                sel.target = t
            observe(f"target {t}" + ("" if ok else " (greyed out)"))

        def do_guard(key: bool = False) -> None:
            if key:
                p.stats["keys"] += 1
                rec.key(UI, K_V, wait())
            else:
                rec.click(UI, G.GUARD_XY, wait())
            if r.guard:
                sel.armed = not sel.armed
            observe(f"{'key V' if key else 'cover'}" + ("" if r.guard else " (greyed out)"))

        def do_ask() -> None:
            p.stats["ask"] += 1
            if py.random() < 0.5:
                p.stats["keys"] += 1
                rec.key(UI, K_A, wait())
            else:
                rec.click(UI, G.ASK_XY, wait())
            st8["asked"] = True
            p.situations.add("ask in the final" if s.in_final() else "ask in a stage")
            observe("問亞瑟的意見")

        def offered() -> list:
            out = [lambda a=a: do_act(a) for a in sorted(r.acts)]
            if sel.act in CLAIM_ACTS:      # the picker is shown only for an action that takes a claim
                out += [lambda e=e: do_ev(e) for e in r.evs]
                out += [lambda c=c: do_claim(c) for c in r.claims(sel.ev) if r.claim_ok(sel.act, c)]
            if sel.act in (3, 7):
                out += [lambda t=t: do_target(t) for t in r.chain if r.target_ok(sel.act, t)]
            if r.guard:
                out.append(do_guard)
            return out

        def greyed() -> list:
            out = []
            if r.mode == 0 and 3 not in r.acts:
                out.append(lambda: do_act(3))
            if r.mode in (1, 2):
                out += [lambda a=a: do_act(a, key=True) for a in (1, 2, 3, 4)]
                out.append(lambda: do_guard(key=True))
            if sel.act in CLAIM_ACTS:
                out += [lambda c=c: do_claim(c) for c in r.rows(sel.ev) if not r.claim_ok(sel.act, c)]
            if sel.act not in (3, 7) and r.chain:
                out += [lambda t=t: do_target(t) for t in r.chain]
            if r.mode == 0 and not r.guard:
                out.append(do_guard)
            if not r.lock_ok(sel):
                out.append(lambda: lock(probe=True))
            return out

        locked = []

        def lock(probe: bool = False) -> None:
            ok = r.lock_ok(sel)
            if py.random() < 0.3:
                p.stats["keys"] += 1
                rec.key(UI, K_ENTER, wait())
            else:
                rec.click(UI, G.LOCK_XY, wait())
            if ok:
                locked.append(r.move(sel))
            else:
                observe("lock (greyed out)")

        def bag_probe() -> None:
            """A claim the warning is about (one that will be noted or refused), chosen to read the warning."""
            cands = [(a, c) for a in (1, 2, 3) if a in r.acts for e in r.bag for c in r.claims(e)
                     if r.claim_ok(a, c) and source(s, a, c) != "table"]
            if not cands:
                py.choice(offered())()
                return
            a, c = py.choice(cands)
            if sel.act != a:
                do_act(a)
            e = G.ev_of(s, c)
            if sel.ev != e:
                do_ev(e)
            if sel.claim != c:
                do_claim(c)

        for _ in range(py.randint(0, 6)):          # wander
            x = py.random()
            if x < 0.2 and greyed():
                p.stats["probes"] += 1
                py.choice(greyed())()
            elif x < 0.32:
                do_ask()
            elif x < 0.45 and r.mode == 0:
                bag_probe()
            else:
                py.choice(offered())()
            if locked:
                break
        if not locked:                              # commit: a legal move, clicked from where we are
            if py.random() < p.skill:
                pa = norm(s, PL.bot(s, d.tell))
                if r.guard and py.random() < 0.2:
                    pa = replace(pa, guard=True)
            elif sel.claim and r.lock_ok(sel) and py.random() < 0.35:
                pa = r.move(replace(sel, armed=sel.armed and r.guard))    # lock what is chosen (a warning: confirmed)
            else:
                a = py.choice(sorted(r.acts))
                pa = py.choice([m for m in r.legal if ACT[m.kind] == a])
            if pa is None or pa not in r.legal:
                raise SystemExit(f"plan {lo}:{seed} R{n}: the committed move {pa} is not legal")
            a = ACT[pa.kind]
            if a == 4 and sel.act != 4 and py.random() < 0.5:
                do_act(a, key=True)
            elif sel.act != a or (a == 7 and sel.target and pa.target is None) or py.random() < 0.1:
                do_act(a)
            if pa.claim is not None:
                e = G.ev_of(s, pa.claim)
                if sel.ev != e:
                    do_ev(e)
                if sel.claim != pa.claim:
                    do_claim(pa.claim)
            if pa.target is not None and sel.target != pa.target:
                do_target(pa.target)
            if r.guard and sel.armed != pa.guard:
                do_guard()
            if py.random() < 0.08:
                do_ask()
            lock()
        pa = locked[0]
        if pa is None or not is_legal(s, pa):
            raise SystemExit(f"plan {lo}:{seed} R{n}: the planned lock {pa} is not legal")
        rec.marks[f"lock{n}"] = rec.t
        for w, a, c in st8["warned"]:
            kind = "noted" if w == "noted" else "wasted"
            if (a, c) != (ACT[pa.kind], pa.claim):
                p.situations.add(f"{kind} cancelled")
        oa = d.action
        s2, ev = resolve_round(s, pa, oa)
        steps = LN.round_steps(s, pa, oa, ev, s2, memo)
        press = LN.press_steps(s2, memo) if not s2.outcome else []
        outro = LN.staged_outro(s2.outcome, memo) if s2.outcome else []
        want = steps + press + outro
        p.rounds.append((s, pa, oa, ev, want, s2))
        p.situations |= round_situations(s, pa, ev, s2, press, steps)
        # -- the playback: fast clicks (anywhere for the first half of the round's steps, then where nothing is while
        # choosing); a text step waits for a click, a click between two steps is lost: twice the shown steps and
        # records and a margin (the clicks after it land on nothing; after the lines after the debate, on the result
        # overlay's card)
        nsteps = len([x for x in want if G.shown(x)])
        nclick = 2 * (nsteps + len(LN.records(ev, s))) + 8
        rec.t += 5
        for k in range(nclick):
            if k >= nsteps + 8:
                rec.click(UI, G.SKIP_XY, SKIP_GAP[0])
                continue
            xy = (py.randint(20, 1260), py.randint(60, 700)) if k < len(steps) // 2 else G.SKIP_XY
            rec.click(UI, xy, py.randint(*SKIP_GAP))
            if py.random() < 0.25:
                rec.click("cutin", G.SKIP_XY, 1)
                p.cutin_clicks.append(rec.t)
        rec.t += TAIL
        s = s2
    p.final = s
    rec.t += 30
    rec.marks["result"] = rec.t
    p.obs.append(Obs(rec.t, n, "result overlay", s, F.Sel(), lang=p.lang_at(rec.t), final=True))
    rec.click(UI, G.RES_BACK_XY, 20)
    rec.marks["back"] = rec.t
    rec.marks["stop"] = rec.t + 60
    p.stats["clicks"] = len(rec.lines) - 1
    return p


# ------------------------------------------------------------------------------------------------ the checks

class At(M3.At):
    """check_d1_m3.At with bisect lookups (the fuzz reads thousands of ticks)."""

    def __init__(self, tr, events) -> None:
        super().__init__(tr, events)
        self._ts = [t for t, *_ in tr.ticks]
        self._wt = {k: [t for t, _ in v] for k, v in self.writes.items()}

    def _i(self, t: int) -> int:
        return bisect_right(self._ts, t) - 1

    def ports(self, t: int) -> dict:
        i = self._i(t)
        return self.tr.ticks[i][1] if i >= 0 else {}

    def vis(self, t: int) -> set:
        i = self._i(t)
        return self.tr.ticks[i][2] if i >= 0 else set()

    def get(self, t: int, port: str):
        if port in self.writes:
            j = bisect_right(self._wt[port], t) - 1
            return self.writes[port][j][1] if j >= 0 else None
        return self.ports(t).get(port)


b = F.b


def label_key(c: str) -> str:
    return sk(F.label_key(c))


def hint_want(o: Obs) -> list:
    """The tell lines' box: the round's lines (ref tell_lines), Arthur's advice in his slot after an ask."""
    L = S[o.lang]
    wl = [(L[w], L[sk(k)]) for w, k in o.hint]
    if not o.asked:
        return wl
    slot = cs.advice_slots(list(o.hint))
    while len(wl) < slot:
        wl.append(("", ""))
    wl[slot - 1] = (L["SPK_ARTHUR"], cs.advice_text(o.lang, o.s))
    return wl


def check_obs(at, o: Obs, head: str) -> list[str]:
    r = Ref(o.s)
    sel = o.sel
    L = S[o.lang]
    bad = []

    def get(port):
        return at.get(o.t, f"{UI}.{port}")

    def eq(port, want, got=None):
        g = get(port) if got is None else got
        if isinstance(want, bool):
            g = b(g)
        elif isinstance(want, (int, float)) and isinstance(g, (int, float)) and abs(g - want) <= 0.0051:
            return
        if g != want:
            bad.append(f"{head}: {port} = {g!r}, ref {want!r}")

    if get("phase") != 0.0:
        bad.append(f"{head}: the round is not being chosen (phase {get('phase')!r}): the screen stopped progressing")
        return bad
    eq("mode", float(r.mode))
    eq("act", float(sel.act))
    ui_acts = set(UI_ACTS.get(int(get("mode") or 0), set()))
    if int(get("mode") or 0) == 0 and b(get("can_dismantle")):
        ui_acts.add(3)
    for a in sorted(ui_acts - r.acts):
        bad.append(f"{head}: the screen offers action {a} ({KIND[a].value}), ref says it is illegal")
    for a in sorted(r.acts - ui_acts):
        bad.append(f"{head}: the screen greys out action {a} ({KIND[a].value}), ref says it is legal")
    if not ui_acts:
        bad.append(f"{head}: nothing is enabled")
    eq("guard_ok", r.guard)
    eq("guard_armed", sel.armed and r.mode == 0)
    eq("can_lock", r.lock_ok(sel))
    eq("need_target", sel.act == 3 and not sel.target)
    eq("picker_on", sel.act in CLAIM_ACTS)
    # the evidence rows: the table's and the bag's (ids, exhibit / source, the chosen one)
    lw = cs.lists(o.s, sel.ev, "")
    tab = [(x["id"], x["exhibit"], b(x["sel"])) for x in (get("ev_table") or [])]
    bag = [(x["id"], x["src"], b(x["sel"])) for x in (get("ev_bag") or [])]
    if tab != lw["table"]:
        bad.append(f"{head}: ev_table {tab} (ref {lw['table']})")
    if bag != lw["bag"]:
        extra = [e for e, *_ in bag if e not in r.bag]
        bad.append(f"{head}: ev_bag {bag} (ref {lw['bag']}; offered but not in ref: {extra})")
    # the chosen evidence's claim rows: ok = the chosen action may use it
    rows = (get("claims") or []) if sel.ev else []
    want_ids = r.rows(sel.ev) if sel.ev else []
    if [c["id"] for c in rows] != want_ids:
        bad.append(f"{head}: claim rows of {sel.ev or '-'}: {[c['id'] for c in rows]} (ref {want_ids})")
    else:
        for c in rows:
            cid = c["id"]
            want_ok = sel.act in CLAIM_ACTS and r.claim_ok(sel.act, cid)
            if b(c["ok"]) != want_ok:
                bad.append(f"{head}: the screen {'offers' if b(c['ok']) else 'greys out'} claim {cid} for action "
                           f"{sel.act}, ref says it is {'legal' if want_ok else 'illegal'}")
            if b(c["sel"]) != (cid == sel.claim):
                bad.append(f"{head}: claim {cid} sel {c['sel']!r} (chosen {sel.claim or '-'})")
            if c["label"] != L[label_key(cid)]:
                bad.append(f"{head}: claim {cid} label {c['label']!r} (want {L[label_key(cid)]!r})")
            if b(c["soph"]) != K.view(o.s, cid).soph:
                bad.append(f"{head}: claim {cid} soph {c['soph']!r}, ref {K.view(o.s, cid).soph}")
            if c.get("note") != D1.e8_note(o.lang, o.s, cid):
                bad.append(f"{head}: claim {cid} tag {c.get('note')!r}, ref {D1.e8_note(o.lang, o.s, cid)!r}")
    claim = sel.claim if sel.act in CLAIM_ACTS else ""
    eq("preview_text", cs.preview_want(o.lang, o.s, sel.act, claim), get("preview_text") or "")
    eq("crack_cost_text", D1.e8_crack(o.lang, o.s, sel.act, claim), get("crack_cost_text") or "")
    eq("desc_text", D1.e8_desc(o.lang, o.s, sel.act, claim, sel.armed and r.mode == 0), get("desc_text") or "")
    # the pre-lock warning of the chosen claim (yellow: will be noted; red: refused, the round is wasted)
    wt, wk = cs.warning(o.lang, o.s, sel.act, claim) if claim else ("", 0.0)
    if (get("warn_text") or "", get("warn_kind") or 0.0) != (wt, wk):
        bad.append(f"{head}: warning {(get('warn_text'), get('warn_kind'))} (ref {(wt, wk)})")
    # his chain (target chips) with the chosen target
    oc = [(x["id"], b(x["sel"]), x["label"]) for x in (get("ochain") or [])]
    want = [(t, t == sel.target, L[sk(CARD[t]["short"])]) for t in r.chain]
    if oc != want:
        bad.append(f"{head}: his chain {oc} (ref {want})")
    # the tell's lines, Arthur's advice after an ask
    got = [(get(w) or "", get(k) or "") for w, k in (("hint_who", "hint"), ("hint2_who", "hint2"))]
    wl = hint_want(o)
    got = got[:len(wl)] if o.asked else [x for x in got if x[1]]
    if got != wl:
        bad.append(f"{head}: tell / advice lines {got} (want {wl})")
    eq("ronpa_ready", cs.header(o.lang, o.s)["ronpa_ready"])
    if o.shown:
        bad += check_shown(at, o, r, head, L)
    return bad


def check_shown(at, o: Obs, r: Ref, head: str, L: dict) -> list[str]:
    s = o.s
    bad = []

    def get(port):
        return at.get(o.t, f"{UI}.{port}")

    def eq(port, want):
        g = get(port)
        if isinstance(want, bool):
            g = b(g)
        if g != want:
            bad.append(f"{head}: {port} = {g!r}, ref {want!r}")

    for k, v in cs.header(o.lang, s).items():        # the topic line, thesis, notebook, break-ready banner
        eq(k, v)
    for port, v in (("hp_me", s.player_hp), ("hp_opp", s.opp_hp)):     # whole numbers, half up
        eq(port, float(max(0, int(v + 0.5))))
    eq("hp_me_max", float(s.ch.player_max_hp))
    eq("hp_opp_max", float(s.ch.opp_max_hp))
    pc = [(x["id"], b(x["crack"]), x["label"]) for x in (get("pchain") or [])]
    want = [(nd.claim, nd.cracked, L[sk(F.short_key(nd.claim))]) for nd in s.player_chain]
    if pc != want:
        bad.append(f"{head}: our chain {pc} (ref {want})")
    eq("tell_on", r.mode in (0, 1))
    t = o.tell
    if t is not None and r.mode in (0, 1):
        clear = t.clarity == Clarity.CLEAR
        eq("tell_clear", clear)
        eq("tell_a", float(OPP_CODE[t.shown[0].value]))
        eq("tell_b", -1.0 if clear else float(OPP_CODE[t.shown[1].value]))
        eq("tell_star", -1.0 if t.star is None else 0.0 if t.star == t.shown[0] else 1.0)
        eq("tell_partial", bool(t.partial))
        key = (CARD[t.card]["tell"] if t.partial else CARD[t.card]["label"]) if t.card else ""
        eq("tell_card", L[sk(key)] if key else "")
    eq("tell_possible", D1.e8_tell(o.lang, s, t) if r.mode in (0, 1) else "")
    for port, want in D1.e8_round(o.lang, s).items():
        eq(port, want)
    return bad


def check_result(at, o: Obs, head: str) -> list[str]:
    """The result overlay (check_d1s_play.check_run's: outcome, grade, rounds, one row per topic), phase 2."""
    s, lang = o.s, o.lang
    L = S[lang]
    rw = {"res_on": True, "res_title": L["UI_V2_SEG_RES_WIN" if s.outcome == "win" else "UI_V2_SEG_RES_LOSE"],
          "res_rounds": cs.fill(lang, "UI_V2_RESULT_ROUNDS", n=s.round - 1), "phase": 2.0}
    g = L["UI_V2_GRADE_LABEL"], L[f"UI_V2_GRADE_{s.grade}"]
    rw["res_grade"] = f"{g[0]}: {g[1]}" if lang == "en" else f"{g[0]}\u3000{g[1]}"
    for i in range(1, CH.acts.n + 1):
        rw[f"res_s{i}"] = cs.done_line(lang, s, i)
    bad = []
    for k, v in rw.items():
        if at.get(o.t, f"{UI}.{k}") != v:
            bad.append(f"{head}: {k} = {at.get(o.t, f'{UI}.{k}')!r} (want {v!r})")
    return bad


def where(pl: Plan, t: int) -> str:
    """The part of seed pl's debate tick t is in: the opening, round n while chosen or played back, the result."""
    shown = [o.t - OBS for o in pl.obs if o.what == "round shown"]
    if t >= pl.rec.marks["result"]:
        return "result"
    n = sum(1 for x in shown if x <= t)
    if n == 0:
        return "opening"
    return f"R{n} ({'choosing' if t < pl.rec.marks[f'lock{n}'] else 'playback'})"


def guard_1614(at, pl: Plan, lo: int, hi: int, notes: list) -> list[str]:
    """Rule 16.14: no removed port in the trace, no stage number / name / round counter in a shown string."""
    tag = f"seed {pl.seed} [{pl.lo}]"
    bad = []
    for x in cs.no_stage_words(at, "16.14", lo, hi):     # the removed ports written, STAGE_WORDS, title cards
        m = re.search(r"t=(\d+)", x)
        bad.append(f"{tag} {where(pl, int(m.group(1))) if m else ''} {x}")
    first: dict = {}
    for t, p, _, _ in at.tr.ticks:
        for k in p:
            if k.startswith(f"{UI}.") and k[len(UI) + 1:] in cs.REMOVED_PORTS and k not in first:
                first[k] = t
    bad += [f"{tag} {where(pl, t)} 16.14: t={t}: the removed port {k} exists in the trace" for k, t in sorted(first.items())]
    design = {lang: {v for k, v in S[lang].items() if not k.startswith("UI_")} for lang in ("zh-TW", "en")}
    rxs = [STAGE_RE] + counter_res()
    seen = set()
    for t, p, v, c in at.tr.ticks:
        if not lo <= t < hi:
            continue
        for k in c:
            val = p.get(k)
            if not isinstance(val, str) or not k.startswith((f"{UI}.", "cutin.")) or (k, val) in seen:
                continue
            m = next((x.search(val) for x in rxs if x.search(val)), None)
            if not m or cs.STAGE_WORDS.search(val):       # (STAGE_WORDS: reported by no_stage_words above)
                continue
            seen.add((k, val))
            if any(val in d for d in design.values()):
                notes.append(f"{tag} {where(pl, t)} 16.14: t={t}: design line in {k} matches {m.group(0)!r}: {val!r}")
            else:
                bad.append(f"{tag} {where(pl, t)} 16.14: t={t}: {k} says {m.group(0)!r}: {val!r}")
    for k, vals in at.writes.items():        # list ports (lists of rows): their strings too
        if not k.startswith(f"{UI}."):
            continue
        for t, rows in vals:
            if not lo <= t < hi:
                continue
            for row in rows if isinstance(rows, list) else []:
                for f_, val in (row.items() if isinstance(row, dict) else ()):
                    if isinstance(val, str) and (k, val) not in seen:
                        m = next((x.search(val) for x in rxs + [cs.STAGE_WORDS] if x.search(val)), None)
                        if m:
                            seen.add((k, val))
                            bad.append(f"{tag} {where(pl, t)} 16.14: t={t}: {k}.{f_} says {m.group(0)!r}: {val!r}")
    return bad


def run(pl: Plan, rec_path: Path) -> tuple[list, str, float]:
    t0 = time.monotonic()
    args = [str(EXE), "run", "--game", harness(pl.lo), "--replay", str(rec_path), "--ticks", str(pl.rec.marks["stop"]),
            "--ports", "--lang", pl.lang0]
    env = dict(os.environ, XTATRIUM_XTFRAME_DIR=XTFRAME)
    p = subprocess.run(args, capture_output=True, env=env, cwd=ROOT)
    out = p.stdout.decode("utf-8").replace("\r\n", "\n")
    err = p.stderr.decode("utf-8").replace("\r\n", "\n")
    if p.returncode != 0:
        raise SystemExit(f"error: xtatrium run {rec_path.name} exited {p.returncode}\n{err}")
    return cp.parse_events(out), err, time.monotonic() - t0


def check(pl: Plan, events: list, err: str, notes: list) -> list[str]:
    tr = cp.Trace(events)
    at = At(tr, events)
    tag = f"seed {pl.seed} [{pl.lo}]"
    bad = []
    for o in pl.obs:
        head = f"{tag} R{o.n} t={o.t} after {o.what}"
        bad += check_result(at, o, head) if o.final else check_obs(at, o, head)
        if len(bad) > 40:
            break
    m = pl.rec.marks
    # the entry: the cards offered at each pick, a stray input changed nothing
    for t in pl.card_clicks:
        if at.get(t - 1, f"{UI}.ent_choose") is not True:
            bad.append(f"{tag} entry t={t}: a card clicked while ent_choose = {at.get(t - 1, f'{UI}.ent_choose')!r}")
    for t in pl.strays:
        if at.get(t + 30, f"{UI}.ent_choose") is not True or any(k == "text" for _, k, _ in cs.ui_events(at, t, t + 30)):
            bad.append(f"{tag} entry t={t}: the advance input while the cards are offered changed the screen")
    # every step from S07 L001 to the last line after the debate
    bad += [f"{tag} {x}" for x in cs.check_steps(at, "opening", pl.lang0, pl.opening, m["begin"], m["lock1"])]
    for n, (s, pa, oa, ev, want, s2) in enumerate(pl.rounds, start=1):
        lo, hi = m[f"lock{n}"], m.get(f"lock{n + 1}", m["result"])
        lang = pl.lang_at(lo)
        bad += [f"{tag} {x}" for x in cs.check_steps(at, f"R{n} t={lo}", lang, want, lo, hi)]
        got = D1.shown_cutins(cs._Tr(at.tr, UI), lo, hi, lang)
        if got != D1.ref_cutins(s, ev):
            bad.append(f"{tag} R{n} t={lo}: cut-ins {got} (ref {D1.ref_cutins(s, ev)})")
        want_f, got_f = cs.floats_want(s, ev), cs.floats_shown(at, lo, hi)     # his and her floating numbers
        if got_f != want_f:
            bad.append(f"{tag} R{n} t={lo}: floating numbers (his, hers) {got_f} (ref {want_f})")
    vis = at.vis(m["back"] + 20)
    if "title" not in vis or UI in vis:
        bad.append(f"{tag} 回到標題 t={m['back']}: visible {sorted(vis)}")
    bad += guard_1614(at, pl, m["begin"], m["back"], notes)
    noise = [ln for ln in err.split("\n") if ln.strip() and not ln.startswith("render: off")]
    if noise:
        bad.append(f"{tag} stderr: " + " | ".join(noise[:5]))
    bigs = [t for t, p, v, c in tr.ticks if "cutin.big_seq" in c or "cutin.stamp_seq" in c]
    pl.stats["cutin hits"] = sum(1 for c in pl.cutin_clicks if any(bt <= c < bt + 96 for bt in bigs))
    return bad


def summary_line(pl: Plan) -> str:
    s = pl.final
    return (f"{pl.lo}:{pl.seed:<4} {pl.lang0:<5} skill {pl.skill:.2f} entry {pl.entry:<4} {s.round - 1:>2} rounds "
            f"{s.outcome:<4} grade {s.grade} {s.end_reason or '-':<12} "
            f"{', '.join(x for x in SITUATIONS + GRADES if x in pl.situations and not x.startswith('entry'))}")


def plan_report(n: int) -> int:
    reached = {x: [] for x in SITUATIONS + GRADES}
    for lo in "FP":
        for seed in range(1, n + 1):
            pl = plan(lo, seed)
            print(summary_line(pl))
            for x in pl.situations:
                if x in reached:
                    reached[x].append(f"{lo}:{seed}")
    for x, js in reached.items():
        print(f"{x}: {len(js)} {' '.join(js[:12])}")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if "--plan" in argv:
        return plan_report(int(argv[argv.index("--plan") + 1]))
    if "--only" in argv:
        lo, sd = argv[argv.index("--only") + 1].split(":")
        jobs = [(lo, int(sd))]
    elif "--seeds" in argv:
        jobs = cycle(int(argv[argv.index("--seeds") + 1]))
    else:
        jobs = default_jobs()
    t_start = time.monotonic()
    compile_game()
    tw = TempWatch().__enter__()
    fails: list[str] = []
    notes: list[str] = []
    reached: dict[str, int] = {x: 0 for x in SITUATIONS + GRADES}
    stats: dict[str, int] = {}
    total_rounds = 0
    plans: list = []
    try:
        for lo in sorted({lo for lo, _ in jobs} - {"F"}):
            build_harness(lo)
        plans = [plan(lo, sd) for lo, sd in jobs]
        paths = []
        for pl in plans:
            path = tw.dir / f"d1sfuzz_{pl.lo}{pl.seed}.atrec"
            path.write_text("\n".join(pl.rec.lines) + "\n", encoding="utf-8", newline="\n")
            paths.append(path)
        old_cp = None
        if os.name == "nt":   # .NET writes redirected output in the console code page: UTF-8 for the children
            import ctypes
            old_cp = ctypes.windll.kernel32.GetConsoleOutputCP()
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        try:
            with ThreadPoolExecutor(max(1, min(len(plans), WORKERS))) as pool:
                results = list(pool.map(run, plans, paths))
        finally:
            if old_cp:
                ctypes.windll.kernel32.SetConsoleOutputCP(old_cp)
        for pl, (events, err, secs) in zip(plans, results):
            bad = check(pl, events, err, notes)
            total_rounds += pl.final.round - 1
            for x in pl.situations:
                if x in reached:
                    reached[x] += 1
            for k, v in pl.stats.items():
                stats[k] = stats.get(k, 0) + v
            line = f"{summary_line(pl)} ({secs:.1f} s)"
            if bad:
                fails.append(f"{pl.lo}:{pl.seed}")
                print(f"FAIL {line}\n  " + "\n  ".join(bad[:30]))
            else:
                print(f"PASS {line}")
        for path in paths:
            path.unlink(missing_ok=True)
    finally:
        for lo in LOADOUTS:
            if lo != "F":
                shutil.rmtree(ROOT / harness(lo), ignore_errors=True)
    print(f"{len(plans)} debates, {total_rounds} rounds; situations: "
          + ", ".join(f"{x} {reached[x]}" for x in SITUATIONS + GRADES))
    print("around them: " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    print("coverage (situation: the seeds that reached it):")
    for x in SITUATIONS + GRADES:
        js = [f"{pl.lo}:{pl.seed}" for pl in plans if x in pl.situations]
        print(f"  {x:<18} {len(js):>3}  {' '.join(js)}")
    for x in notes:
        print(f"NOTE {x}")
    missing = [x for x in SITUATIONS + GRADES if not reached[x]]
    if missing and jobs == default_jobs():
        fails.append("coverage")
        print(f"FAIL coverage: never reached: {', '.join(missing)}")
    tw.__exit__(None, None, None)
    if tw.leaks:
        fails.append("temp")
        print("FAIL temp: left behind: " + ", ".join(tw.leaks))
    print(f"time {time.monotonic() - t_start:.0f} s")
    print("ok" if not fails else f"FAILED: {', '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
