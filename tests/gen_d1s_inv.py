# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the recordings of chapter 103's investigation writing (docs/flows.md §4.18, tests/README.md) for
tests/check_d1s_inv.py, and the model of what the investigation shows that tests/gen_d1s_chapter.py also clicks with.

The model (``Inv``) follows the data tables, not the flow: a hotspot without a talk shows its note (description and
Arthur's line), a click adds her thought (step 2), a click closes it; a talk hotspot plays its rows on the vn the first
time (a click per row), grants what the hotspot gives when it is over, then shows the one-line notes (what was found,
the talk's thoughts on discovery, the thoughts that wait for a note, in that order); later it shows the repeat line.
A thought that waits for a note waits from the first moment the item and the note are both there and plays at the
first idle moment (after the note, talk or one-line note that made it wait), once. After an appraisal, Arthur's line,
a click on it, her line. Every step is a mark with what the screen must show (keys, rendered by the check).

Recordings (game `.`, no harness):

* ``d1s_inv1``: the version row ``staged``, the story, then the investigation with every item found before its note
  (STUDY, ATTIC, PARLOR, BASEMENT, BEDROOM, HALL), every talk, every repeat line, the evidence list: A01 and A04 with
  her line, every card's thoughts and private views.
* ``d1s_inv2``: chapter 103 again with every note found before its item (HS04, HS05, HS13 first), then A02 with her
  line and A01 left before its click (her line waits and plays in the investigation when the list closes).
* ``d1s_inv101``: chapter 101 (the version row ``old``, its warm-up), every hotspot, the evidence list (A01, A04):
  none of chapter 103's writing shows.

Marks and expectations in tests/d1s_inv_ticks.json.

Usage (from the project root):
    uv run tests/gen_d1s_inv.py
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
import gen_d1_m3 as gm  # noqa: E402
import gen_d1_play as gd  # noqa: E402
import gen_d1_story as gs  # noqa: E402

DATA = ROOT / "data"


def _load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


SPOT = {s["id"]: s for s in _load("flow/d1iSpot.json")}
ITEM = {i["id"]: i for i in _load("flow/d1iItem.json")}
THOUGHT = {t["id"]: t for t in _load("flow/d1iThought.json")}
NEED = {t["id"]: (t["ev"], t["need"]) for t in _load("d1sInvThought.json") if t["when"] == "note"}
TALK = {t["spot"]: t for t in _load("d1sTalk.json")}
CLAIM = _load("flow/d1iClaim.json")
SCRIPT = _load("script.json")
SPOT_XY = {s["id"]: gm.spot_xy(s) for s in gm.SPOTS}
SCENE_OF = {s["id"]: s["scene"] for s in gm.SPOTS}

POP_WAIT = 12        # ticks from a click on d1inv to the next one (the note is up)
PEND_WAIT = 14       # a waiting thought shows two beats after the note before it closes
VN_WAIT = 30         # vn clicks (the standees' fade-in is over)
TALK_IN = 30         # the hotspot click -> the first vn click (the vn shows one tick later)
TALK_OUT = 16        # the last vn click -> what the investigation shows next
REMARK_XY = (800, 400)   # d1book #remark (the appraisal's line; a click shows her line)
STAGED = "staged"


def talk_rows(scene_key: str) -> list[dict]:
    return sorted((r for r in SCRIPT if r["sceneKey"] == scene_key and r["playable"]), key=lambda r: r["seq"])


class Rec(gm.Rec):
    def __init__(self, game: str = ".", seed: int = 1) -> None:
        super().__init__(game, seed)
        self.exp: list[dict] = []

    def expect(self, after: int, **what) -> None:
        """What the screen shows `after` ticks from now (a mark with its expectation)."""
        self.exp.append({"t": self.t + after, **what})


class Inv:
    """Chapter 103's investigation as the data says it plays (see the module docstring), driving a Rec."""

    def __init__(self, r: Rec, staged: bool = True) -> None:
        self.r, self.staged = r, staged
        self.seen: set[str] = set()
        self.have: list[str] = []
        self.notes: set[str] = set()
        self.shown: list[str] = []       # thoughts shown, in the order they were
        self.pend: list[str] = []
        self.appr: list[str] = []
        self.loc = gm.SCENES[0]

    # ---- the place
    def go(self, scene: str) -> None:
        if scene != self.loc:
            self.r.click("d1inv", gm.loc_xy(gm.SCENES.index(scene)), 10)
            self.r.t += 20
            self.loc = scene

    # ---- what is found
    def grant(self, sid: str) -> tuple[list[str], bool]:
        s = SPOT[sid]
        ev = [x for x in s["ev"].split(",") if x]
        pnote = bool(s["note"]) or bool(s["pairNote"] and s["pair"] in self.seen)
        if sid not in self.seen:
            self.seen.add(sid)
            self.have += [x for x in ev if x not in self.have]
            if s["note"]:
                self.notes.add(s["note"])
            if s["pairNote"] and s["pair"] in self.seen:
                self.notes.add(s["pairNote"])
        return ev, pnote

    def check_notes(self) -> None:
        for tid, (ev, need) in NEED.items():
            if ev in self.have and need in self.notes and tid not in self.shown and tid not in self.pend:
                self.pend.append(tid)

    def one_line(self, title: str, line: str, spk: str, got: list[str] | None, note: bool, label: str) -> None:
        """A one-line note is up: mark it, then the dismiss click."""
        self.r.expect(POP_WAIT - 2, kind="pop", label=label, title=title, body="", spk=spk, line=line, line2="",
                      got=got, note=note)
        self.r.click("d1inv", gm.SHADE, POP_WAIT)

    def idle(self, got: list[str] | None = None, note: bool = False, title: str = "") -> None:
        """The waiting notes at the first idle moment (the first one may say what a talk gave)."""
        first = True
        while self.pend or (first and (got is not None or note)):
            tid = self.pend.pop(0) if self.pend else ""
            if tid:
                self.shown.append(tid)
            t = title if first and (got is not None or note) else THOUGHT[tid]["title"]
            self.one_line(t, THOUGHT[tid]["text"] if tid else "", "SPK_SHEREFOX" if tid else "",
                          got if first else None, note if first else False, f"pend:{tid or 'got'}")
            first = False

    # ---- a hotspot
    def visit(self, sid: str) -> None:
        r, s = self.r, SPOT[sid]
        self.go(SCENE_OF[sid])
        if not self.staged or not s["talk"]:
            first = sid not in self.seen
            ev, pnote = self.grant(sid)
            got = ev if ev else None
            r.click("d1inv", SPOT_XY[sid], 10)
            r.expect(POP_WAIT - 2, kind="pop", label=f"{sid}:1", title=s["name"], body=s["desc"], spk="SPK_ARTHUR",
                     line=s["art"], line2="", got=got, note=pnote)
            if self.staged:
                if first:
                    self.check_notes()
                r.click("d1inv", gm.SHADE, POP_WAIT)
                r.expect(POP_WAIT - 2, kind="pop", label=f"{sid}:2", title=s["name"], body=s["desc"],
                         spk="SPK_ARTHUR", line=s["art"], line2=s["thKey"], got=got, note=pnote)
                if s["th"] not in self.shown:
                    self.shown.append(s["th"])
            r.click("d1inv", gm.SHADE, POP_WAIT)
            if self.staged:
                r.t += 2
                self.idle()
            r.t += 4
            return
        if sid in self.seen:      # the repeat line
            r.click("d1inv", SPOT_XY[sid], 10)
            self.one_line(s["name"], s["rep"], s["repSpk"], None, False, f"{sid}:repeat")
            r.t += 4
            return
        rows = talk_rows(s["talk"])
        before = len(self.have)
        r.click("d1inv", SPOT_XY[sid], 10)
        r.t += TALK_IN - VN_WAIT
        for row in rows:
            r.expect(VN_WAIT - 2, kind="vn", label=f"{sid}:{row['id']}", row=row["id"])
            r.click("vn", gs.VN, VN_WAIT)
        ev, pnote = self.grant(sid)
        self.pend += [x for x in s["tth"].split(",") if x]
        self.check_notes()
        r.expect(TALK_OUT - 4, kind="back", label=f"{sid}:back", new=len(self.have) - before, have_n=len(self.have))
        r.t += TALK_OUT
        self.idle(ev if ev else None, pnote, s["name"])
        r.t += 4

    # ---- the evidence list
    def open_book(self) -> None:
        self.r.click("d1inv", gm.BOOK_BTN, 10)
        self.r.t += 20

    def card(self, eid: str) -> None:
        self.r.click("d1book", gm.card_xy(self.found().index(eid)), 12)

    def found(self) -> list[str]:
        return [i for i in gm.ITEMS if i in self.have]

    def appraise(self, eid: str, click: bool = True) -> None:
        r, it = self.r, ITEM[eid]
        self.card(eid)
        r.click("d1book", gm.APPRAISE, 12)
        self.appr.append(it["appr"])
        more = self.staged and bool(it["aprTh"])
        r.expect(10, kind="remark", label=f"{eid}:arthur", spk="SPK_ARTHUR", line=it["aprLine"], more=more)
        r.t += 12
        if click and more:
            r.click("d1book", REMARK_XY, 6)
            self.shown.append(it["aprTh"])
            r.expect(10, kind="remark", label=f"{eid}:her", spk="SPK_SHEREFOX", line=it["aprThKey"], more=False)
            r.t += 12
        elif more:
            self.pend.append(it["aprTh"])

    def look(self, eid: str) -> None:
        """Select a card: its thoughts so far (data order) and its private views' labels."""
        self.card(eid)
        it = ITEM[eid]
        ths = [it[f"thKey{k}"] if it[f"th{k}"] in self.shown else "" for k in (1, 2, 3)]
        opts = ["-"] + [c["id"] for c in CLAIM if c["evidence"] == eid and c["id"] not in ("-", "~")
                        and (not c["unlock"] or c["unlock"] in self.notes or c["unlock"] in self.appr)]
        lab = {c["id"]: c["labelS" if self.staged else "label"] for c in CLAIM}
        self.r.expect(10, kind="card", label=f"{eid}:card", thoughts=ths, on=any(ths),
                      opts=[lab[o] for o in opts], dy=0 if it["appr"] else -58)
        self.r.t += 12

    def close_book(self) -> None:
        self.r.click("d1book", gm.BOOK_X, 10)
        self.r.t += 2
        if self.staged:
            self.idle()
        self.r.t += 4


def story(r: Rec) -> None:
    gd.choose(r, STAGED, 40)
    r.t += 30
    r.click("paper", gs.PAPER, gs.WAIT)
    for scene in ("S02", "S03", "search_permit"):
        for _ in gs.scene_lines(scene):
            r.click("vn", gs.VN, gs.WAIT)
    r.t += 60
    r.marks["inv"] = r.t


TALK_SPOTS = [s for s in TALK]
# the first run: every item before its note
RUN1 = ["HS08", "HS09", "HS10", "HS11", "HS12", "HS14", "HS13", "HS19", "HS20", "HS21", "HS01", "HS04", "HS06",
        "HS07", "HS02", "HS03", "HS05", "HS15", "HS16", "HS17", "HS18", "HS22", "HS23", "HS24", "HS25", "HS26",
        # the repeat lines
        "HS26", "HS25", "HS18", "HS13", "HS02", "HS03", "HS05"]
# the second run: every note before its item
RUN2 = ["HS04", "HS05", "HS13", "HS09", "HS10", "HS11", "HS08", "HS20"]


def run1() -> dict:
    r = Rec()
    story(r)
    inv = Inv(r)
    for sid in RUN1:
        inv.visit(sid)
    r.marks["inv_done"] = r.t
    inv.open_book()
    inv.appraise("E01")
    inv.appraise("E04")
    for e in inv.found():
        inv.look(e)
    inv.close_book()
    r.marks["end"] = r.t
    end = r.write("d1s_inv1", 40)
    return {"ticks": end, "marks": r.marks, "exp": r.exp, "shown": inv.shown, "have": inv.have,
            "notes": sorted(inv.notes)}


def run2() -> dict:
    r = Rec()
    story(r)
    inv = Inv(r)
    for sid in RUN2:
        inv.visit(sid)
    inv.open_book()
    inv.appraise("E02")
    inv.look("E02")
    inv.appraise("E01", click=False)
    r.marks["a01_left"] = r.t
    inv.look("E09")          # leaving E01 before the click: her line waits
    inv.close_book()         # ... and plays now
    inv.open_book()
    for e in ("E01", "E02", "E03", "E09", "E10"):
        inv.look(e)
    inv.close_book()
    r.marks["end"] = r.t
    end = r.write("d1s_inv2", 40)
    return {"ticks": end, "marks": r.marks, "exp": r.exp, "shown": inv.shown, "have": inv.have,
            "notes": sorted(inv.notes)}


def run101() -> dict:
    r = Rec()
    gs.story(r, gs.RUNS["clean"])
    inv = Inv(r, staged=False)
    for s in gm.SPOTS:
        inv.visit(s["id"])
    inv.open_book()
    inv.appraise("E01")
    inv.appraise("E04")
    for e in inv.found():
        inv.look(e)
    inv.close_book()
    r.marks["end"] = r.t
    end = r.write("d1s_inv101", 40)
    return {"ticks": end, "marks": r.marks, "exp": r.exp}


def main() -> int:
    out = {"inv1": run1(), "inv2": run2(), "inv101": run101()}
    (TESTS / "d1s_inv_ticks.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                                             newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
