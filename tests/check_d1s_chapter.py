# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Replay chapter 103, the whole new demo chapter (tests/gen_d1s_chapter.py; docs/flows.md §4.17, tests/README.md),
headless in zh-TW and in English, and check it against the data tables and the reference model:

- the story: the S01 paper, S02, S03, then search_permit's six lines in order with their speakers and name plates,
  then the investigation; the warm-up (d1warm) never shows in chapter 103;
- the investigation: 2 appraisals (A01, A04), a third refused; the notes page without W1-W3 (as in chapter 101);
- the carry screen: E01 not listed, the limit 8 (count, full, a ninth refused), Ask Arthur's L011 only with fewer
  than 8 (the first run carries 8, the second 7);
- the staged debate: its first choosing screen's table and bag equal the reference model's for the loadout handed
  over (both runs: ref routes_acts FULL + A01, A04 + every note; then SECOND_CARRY + A01 + the notes found); the result
  overlay's button reads 繼續 and goes on to the result step;
- the ending: S08 (ref epilogue of route 1's final state), the result screen (grade, rounds, outcome, reputation rows,
  favour), the S09 paper version and body, S10, S11 and back to the title;
- 103 -> 101 -> 103 in one session: chapter 101 starts clean after 103 (its warm-up, two appraisals, nothing found,
  no W1-W3, 13 carry rows with the limit 9) and plays to the end; chapter 103 again starts clean (nothing found, two
  appraisals, an empty notes page).

No `warning:` / `error:` line on stderr; no temp files left; the harness is removed.

Usage (from the project root):
    uv run tests/check_d1s_chapter.py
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
import check_d1_full as cf  # noqa: E402
import check_d1_m3 as cm  # noqa: E402
import check_d1_play as cd  # noqa: E402
import check_d1s_play as cs  # noqa: E402
import check_playthrough as cp  # noqa: E402
import gen_d1_m3 as gm  # noqa: E402
import gen_d1s_chapter as G  # noqa: E402
import gen_d1s_play as GS  # noqa: E402
from sherefox_ref.v2.data import load_chapter  # noqa: E402
from sherefox_ref.v2.epilogue import epilogue  # noqa: E402
from sherefox_ref.v2.model import initial_state  # noqa: E402
from sherefox_ref.v2.resolve import resolve_round  # noqa: E402
from sherefox_ref.v2.results import compute  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import compile_game  # noqa: E402

S = cd.S
CH = load_chapter("d01s")
LANGS = ("zh-TW", "en")
SCRIPT = {r["id"]: r for r in json.loads((ROOT / "data" / "script.json").read_text(encoding="utf-8"))}
BRIDGE = [f"SCN_D01S_{G.BRIDGE}_{n}" for n in range(1, 7)]
OBS_W = ["OBS_D01_W1", "OBS_D01_W2", "OBS_D01_W3"]


def fill(lang: str, key: str, **vals) -> str:
    out = S[lang][key]
    for k, v in vals.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def series(at, port: str, lo: int, hi: int) -> list:
    """The values `port` takes in (lo, hi], consecutive repeats dropped."""
    out = []
    for t, p, _, _ in at.tr.ticks:
        if lo < t <= hi and port in p and (not out or out[-1] != p[port]):
            out.append(p[port])
    return out


def visible_between(at, ui: str, lo: int, hi: int) -> list[int]:
    return [t for t, _, v, _ in at.tr.ticks if lo <= t <= hi and ui in v]


class Checker:
    def __init__(self, at, lang: str, marks: dict, shown: list) -> None:
        self.at, self.lang, self.m, self.shown = at, lang, marks, shown
        self.L = S[lang]
        self.bad: list[str] = []

    def eq(self, what: str, got, want) -> None:
        if got != want:
            self.bad.append(f"{what}: {str(got)[:300]!r} (want {str(want)[:300]!r})")

    def get(self, t: int, port: str):
        return self.at.get(t, port)

    # ---- the story and the bridge scene
    def story(self, px: str, lo: int, hi: int) -> None:
        at, L, m = self.at, self.L, self.m
        t = m[px + "paper"]
        self.eq(f"{px}S01 paper", ("paper" in at.vis(t), self.get(t, "paper.headline")), (True, L["HEAD_D01"]))
        rows = [(lid, t) for scr, lid, t in self.shown if lo <= t <= hi and scr == "vn"]
        ids = [lid for lid, _ in rows]
        want = G.gs.scene_lines("S02") + G.gs.scene_lines("S03") + BRIDGE
        self.eq(f"{px}lines played", ids, want)
        for lid, t in rows:
            row = SCRIPT[lid]
            spk = L[row["speaker"]] if row["speaker"] and row["focus"] else ""   # no plate without a figure in focus
            got = (sorted(at.vis(t) & {"vn", "d1warm", "d1inv"}), self.get(t, "vn.line"), self.get(t, "vn.speaker"))
            self.eq(f"{px}{lid} on the vn", got, (["vn"], L[row["text"]], spk))
        # the bridge scene: the scene file's speakers (the name plates), in order, each in focus on the stage
        self.eq(f"{px}search_permit focus", [SCRIPT[x]["focus"] > 0 for x in BRIDGE], [True] * 6)
        spk = [SCRIPT[x]["speaker"] for x in BRIDGE]
        self.eq(f"{px}search_permit speakers", spk, ["SPK_MRS_HYDE", "SPK_INSPECTOR_BASKERVILLE", "SPK_SHEREFOX",
                                                     "SPK_INSPECTOR_BASKERVILLE", "SPK_D01_CEDRIC", "SPK_ARTHUR"])
        self.eq(f"{px}investigation after search_permit", "d1inv" in at.vis(m[px + "inv"] + 20), True)
        self.eq(f"{px}the warm-up never shows", visible_between(at, "d1warm", lo, hi), [])

    # ---- the investigation
    def investigation(self, px: str, apprs: tuple, third: bool) -> None:
        L, m = self.L, self.m
        t = m[px + "inv"] + 20
        self.eq(f"{px}investigation: 2 appraisals", self.get(t, "d1inv.appr_text"), fill(self.lang, "UI_V2_APPRAISE_LEFT", n=2))
        self.eq(f"{px}investigation: nothing found yet", self.get(t, "d1inv.book_new"), 0.0)
        self.eq(f"{px}investigation: no place done", [x.get("done") for x in self.get(t, "d1inv.locs") or []],
                [False] * 6)
        # nothing on the notes page yet (a clean start; W1-W3 are granted but, as in chapter 101, not on the page)
        self.eq(f"{px}notes page at the start", self.get(t, "d1book.pnotes"), [])
        for i, a in enumerate(apprs):
            left = 2 - i - 1
            want = fill(self.lang, "UI_V2_APPRAISE_LEFT", n=left) if left > 0 else L["UI_V2_APPRAISE_NONE"]
            t = m[f"{px}appr_{a}"]
            self.eq(f"{px}appraisal {a}", (self.get(t, "d1book.appraised"), self.get(t, "d1book.appr_left")),
                    (True, want))
        if third:
            t = m[px + "third_sel"]
            self.eq(f"{px}a third appraisal is not offered", (self.get(t, "d1book.can_appraise"),
                                                             self.get(t, "d1book.appr_left")),
                    (False, L["UI_V2_APPRAISE_NONE"]))
            t = m[px + "third"]
            self.eq(f"{px}a third appraisal is refused", (self.get(t, "d1book.appraised"),
                                                         self.get(t, "d1inv.appr_text")),
                    (False, L["UI_V2_APPRAISE_NONE"]))
        t = m[px + "notes_page"]
        names = [x["name"] for x in self.get(t, "d1book.pnotes") or []]
        self.eq(f"{px}notes page: no W1-W3", [n for n in names if n in [L[k] for k in OBS_W]], [])

    # ---- the carry screen
    def carry(self, px: str, found: list[str], chosen: tuple, asks: list[str], full: bool) -> None:
        L, m = self.L, self.m
        t = m[px + "carry"]
        rows = [e for e in found if e != G.HOST]
        self.eq(f"{px}carry list (no E01)", [x.get("id") for x in self.get(t, "d1carry.items") or []], rows)
        self.eq(f"{px}carry count", self.get(t, "d1carry.count_text"),
                fill(self.lang, "SCR_D01_S06_L002", n=0, max=G.CARRY_LIMIT))
        t = m[px + "chosen"]
        n = len(chosen)
        self.eq(f"{px}carry count with {n}", (self.get(t, "d1carry.count_text"), self.get(t, "d1carry.full")),
                (fill(self.lang, "SCR_D01_S06_L002", n=n, max=G.CARRY_LIMIT), n >= G.CARRY_LIMIT))
        said = [self.get(m[f"{px}ask{k}"], "d1carry.say1") for k in (0, 1, 2)]
        self.eq(f"{px}Ask Arthur", said, [L[f"SCR_D01_S06_{x}"] for x in asks])
        l011 = L["SCR_D01_S06_L011"]
        if n >= G.CARRY_LIMIT:
            self.eq(f"{px}L011 never with {n} chosen", l011 in series(self.at, "d1carry.say1", m[px + "carry"],
                                                                     m[px + "confirm"]), False)
        if full:
            t = m[px + "ninth"]
            sel = [x["id"] for x in self.get(t, "d1carry.items") or [] if x.get("sel")]
            self.eq(f"{px}a ninth does not fit", (self.get(t, "d1carry.say1"), len(sel)),
                    (L["UI_V2_CARRY_FULL"], G.CARRY_LIMIT))
        t = m[px + "confirm"]
        left = [e for e in rows if e not in chosen]
        sep = L["UI_TAG_SEP"]
        self.eq(f"{px}confirm lists what stays (never E01)", (self.get(t, "d1carry.phase"),
                                                             self.get(t, "d1carry.confirm_text")),
                (1.0, fill(self.lang, "SCR_D01_S06_L009",
                           list=sep.join(L[gm_name(e)] for e in left))))

    # ---- the staged debate's first choosing screen
    def first_screen(self, px: str, after: int, loadout) -> None:
        t = next((t for t, p, v, _ in self.at.tr.ticks if t > after and "d1sdebate" in v
                  and p.get("d1sdebate.phase") == 0.0 and self.get(t, "d1sdebate.ev_table")), None)
        if t is None:
            self.bad.append(f"{px}debate: no choosing screen")
            return
        t += 5            # (the first click of round 1 comes 12 ticks after it at the earliest)
        s0 = initial_state(loadout, CH, G.ENTRY)
        lw = cs.lists(s0, "", "")
        tab = self.get(t, "d1sdebate.ev_table") or []
        bag = self.get(t, "d1sdebate.ev_bag") or []
        self.eq(f"{px}debate: choosing", self.get(t, "d1sdebate.phase"), 0.0)
        self.eq(f"{px}debate: table", [(r["id"], r["exhibit"], r["sel"]) for r in tab], lw["table"])
        self.eq(f"{px}debate: bag", [(r["id"], r["src"], r["sel"]) for r in bag], lw["bag"])
        on_screen = {r["id"] for r in tab + bag}
        self.eq(f"{px}debate: nothing left behind is offered", sorted(on_screen - set(loadout.carried) - {G.HOST, "NOEV", "CATCH"}), [])

    # ---- the ending
    def ending(self) -> None:
        L, m, at = self.L, self.m, self.at
        rounds = GS.forced(G.ROUTE)
        s, pa, oa = rounds[-1]
        final = resolve_round(s, pa, oa)[0]
        e, res = epilogue(final), compute(final)
        t = m["result"]
        self.eq("result overlay: button 繼續", (self.get(t, "d1sdebate.res_on"), self.get(t, "d1sdebate.res_back_text")),
                (True, L["BTN_RES_CONTINUE"]))
        for lid in e.s08:
            t = m[f"s08_{lid}"]
            self.eq(f"{lid} on the vn", ("vn" in at.vis(t), self.get(t, "vn.line")), (True, L[lid]))
        t = m["over"]
        self.eq("result screen shown", "d1result" in at.vis(t), True)
        self.eq("result grade (d1sGrade)", self.get(t, "d1result.grade_text"), L[f"UI_V2_GRADE_{e.grade}"])
        self.eq("result rounds (d1sRound - 1)", self.get(t, "d1result.rounds_text"),
                fill(self.lang, "UI_V2_RESULT_ROUNDS", n=e.rounds))
        self.eq("result win (d1sOutcome)", self.get(t, "d1result.win"), 1.0 if res.outcome == "win" else 0.0)
        want_rep = [{"label": L[cf.REP_KEY[n]].replace("{n}", str(c)), "up": 1 if d > 0 else 0}
                    for n, d, c in e.reputation]
        self.eq("result reputation rows (d1sEpRep)", self.get(t, "d1result.rep"), want_rep)
        want_fav = [{"text": L["UI_V2_FAVOR_LINE"].replace("{name}", L[cf.FAV_NAME[w]])
                     .replace("{delta}", ("+" if d > 0 else "−") + str(abs(d)))} for w, d in e.favour]
        if want_fav:
            self.eq("result favour rows (d1sFav*)", self.get(t, "d1result.fav"), want_fav)
        self.eq("result favour shown", self.get(t, "d1result.fav_on"), bool(want_fav))
        t = m["s09"]
        self.eq("S09 paper (d1sPaper)", ("paper" in at.vis(t), self.get(t, "paper.headline")),
                (True, L[f"HEAD_D01_CLOSE_{e.paper.upper()}"]))
        sep = " " if self.lang == "en" else ""
        self.eq("S09 body (d1sEpS09)", self.get(t, "paper.body"),
                "".join([L[e.paper_lines[1]]] + [sep + L[x] for x in e.paper_addenda]))
        for lid in e.s10:
            t = m[f"s10_{lid}"]
            self.eq(f"{lid} on the vn (d1sEpS10)", ("vn" in at.vis(t), self.get(t, "vn.line")), (True, L[lid]))
        self.eq("S11 shown", "d1end" in at.vis(m["s11"]), True)
        self.eq("back to title", sorted(at.vis(m["back"]) & {"title", "vn", "paper", "d1sdebate", "d1result", "d1end"}),
                ["title"])
        self.summary = f"grade {e.grade}, {e.rounds} rounds, paper {e.paper}, notes {e.notes}"

    # ---- chapter 101 in the middle
    def old(self) -> None:
        L, m, at = self.L, self.m, self.at
        self.eq("101: S01 paper", ("paper" in at.vis(m["old_paper"]), self.get(m["old_paper"], "paper.headline")),
                (True, L["HEAD_D01"]))
        self.eq("101: the warm-up plays", bool(visible_between(at, "d1warm", m["old_paper"], m["old_inv"])), True)
        t = m["old_inv"] + 20
        self.eq("101: investigation clean", (self.get(t, "d1inv.appr_text"), self.get(t, "d1inv.book_new"),
                                             [x.get("done") for x in self.get(t, "d1inv.locs") or []],
                                             self.get(t, "d1book.pnotes")),
                (fill(self.lang, "UI_V2_APPRAISE_LEFT", n=2), 0.0, [False] * 6, []))
        t = m["old_carry"]
        self.eq("101: carry list and limit", ([x.get("id") for x in self.get(t, "d1carry.items") or []],
                                             self.get(t, "d1carry.count_text")),
                (gm.ITEMS, fill(self.lang, "SCR_D01_S06_L002", n=0, max=9)))
        self.eq("101: the D01 debate", bool(visible_between(at, "d1debate", m["old_go"], m["old_end"])), True)
        self.eq("101: no staged screen", visible_between(at, "d1sdebate", m["old_paper"], m["old_back"]), [])
        self.eq("101: result screen", "d1result" in at.vis(m["old_over"]), True)
        self.eq("101: back to title", "title" in at.vis(m["old_back"]), True)


def gm_name(e: str) -> str:
    from gen_inv_v2 import item_keys
    return item_keys(e)[0]


def check(lang: str, info: dict, fails: list) -> None:
    m = info["marks"]
    events, err = cd.run(G.NAME, G.GAME, info["ticks"], lang)
    tr = cp.Trace(events)
    at = cm.At(tr, events)
    at.marks = m
    c = Checker(at, lang, m, info["shown"])
    c.bad += cf.check_settled(at)
    # 1. chapter 103
    c.story("", 0, m["old_paper"] - 10)
    c.investigation("", G.LOADOUT.appraisals, third=True)
    c.carry("", gm.ITEMS, G.LOADOUT.carried, ["L008", "L007", "L012"], full=True)
    c.first_screen("", m["begin"], G.LOADOUT)
    c.ending()
    # 2. chapter 101
    c.old()
    # 3. chapter 103 again
    c.story("again_", m["old_back"], info["ticks"])
    c.investigation("again_", G.SECOND_APPR, third=False)
    found = [i for i in gm.ITEMS if any(i in s["ev"].split(",") for s in G.second_spots())]
    c.carry("again_", found, G.SECOND_CARRY, ["L008", "L007", "L011"], full=False)
    c.first_screen("again_", m["again_begin"], G.second_loadout())
    noise = [ln for ln in err.split("\n") if ln.strip() and not ln.startswith("render: off")]
    if noise:
        c.bad.append("stderr: " + " | ".join(noise[:5]))
    label = f"chapter 103 -> 101 -> 103 [{lang}]"
    if c.bad:
        fails.append(label)
        print(f"FAIL {label}: " + "; ".join(c.bad[:25]))
    else:
        print(f"PASS {label}: search_permit 6 lines; 2 appraisals; carry {len(G.LOADOUT.carried)} of "
              f"{len(gm.ITEMS) - 1} (no E01) and {len(G.SECOND_CARRY)}; table and bag = ref for both loadouts; "
              f"{c.summary}; 101 clean between; 103 clean again")


def main() -> int:
    t0 = time.perf_counter()
    compile_game()
    tw = TempWatch().__enter__()
    fails: list[str] = []
    try:
        if subprocess.run([sys.executable, str(TESTS / "gen_d1s_chapter.py")], cwd=ROOT).returncode != 0:
            raise SystemExit("gen_d1s_chapter failed")
        info = json.loads((TESTS / f"{G.NAME}_ticks.json").read_text(encoding="utf-8"))
        for lang in LANGS:
            check(lang, info, fails)
    finally:
        G.remove_harness()
    tw.__exit__(None, None, None)
    if tw.leaks:
        fails.append("temp")
        print("FAIL temp: left behind: " + ", ".join(tw.leaks))
    print(f"{time.perf_counter() - t0:.0f} s")
    print("ok" if not fails else f"FAILED: {', '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
