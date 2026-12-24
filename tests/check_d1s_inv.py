# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Replay chapter 103's investigation writing (tests/gen_d1s_inv.py; docs/flows.md §4.18, tests/README.md) headless in
zh-TW and English and check it against the data tables:

- every hotspot without a talk: its note shows the description and Arthur's line, a click adds her thought (the
  string keys of d1iSpot desc / art / thKey), a click closes it;
- every talk: its rows on the vn in order (text, name plate, the three figures, focus, background; the quick bar
  hidden), then the investigation again with what the hotspot gives (the list button's count; the one-line note's
  UI_V2_GOT / UI_V2_GOT_NOTE), its thoughts on discovery; a second click shows the repeat line (the person's plate);
- the thoughts that wait (A01, A02, A04; PN3, PN4, OBS01 in both orders: the item first, the note first): each plays
  once, at the moment the model says (her line after the appraisal's, or the one-line note), and then stays on the
  item's card (d1book thought1..3) with the private views in the design's wording (every view of the chapter seen);
- chapter 101 (d1s_inv101): none of it (no second line, no card thoughts, no click after an appraisal, no vn during
  the investigation, the views' labels are CLM_D01_*).

No `warning:` / `error:` line on stderr; no temp files left.

Usage (from the project root):
    uv run tests/check_d1s_inv.py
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
import check_playthrough as cp  # noqa: E402
import gen_d1s_inv as G  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import compile_game  # noqa: E402

S = cd.S
LANGS = ("zh-TW", "en")
ROW = {r["id"]: r for r in G.SCRIPT}
VIEW_KEYS = {v["label"] for v in G._load("d1sInvView.json")}
LATE = [t["id"] for t in G._load("d1sInvThought.json") if t["when"] != "found"]


class Checker:
    def __init__(self, at, lang: str) -> None:
        self.at, self.lang, self.L = at, lang, S[lang]
        self.bad: list[str] = []
        self.n = 0

    def T(self, key: str) -> str:
        return self.L[key] if key else ""

    def eq(self, what: str, got, want) -> None:
        self.n += 1
        if got != want:
            self.bad.append(f"{what}: {str(got)[:200]!r} (want {str(want)[:200]!r})")

    def get(self, t: int, port: str):
        return self.at.get(t, port)

    def got_text(self, ev: list[str] | None) -> str:
        if not ev:
            return ""
        names = self.L["UI_TAG_SEP"].join(self.L[G.ITEM[e]["name"]] for e in ev)
        return self.L["UI_V2_GOT"].replace("{list}", names)

    def step(self, e: dict) -> None:
        t, k, lab = e["t"], e["kind"], e["label"]
        vis = self.at.vis(t)
        if k == "pop":
            self.eq(f"{lab} @{t} screen", (sorted(vis & {"d1inv", "vn", "d1book"}), self.get(t, "d1inv.popup_on")),
                    (["d1inv"], True))
            got = tuple(self.get(t, f"d1inv.popup_{p}") or "" for p in
                        ("title", "body", "speaker", "line", "line2", "got", "note"))
            want = (self.T(e["title"]), self.T(e["body"]), self.T(e["spk"]), self.T(e["line"]), self.T(e["line2"]),
                    self.got_text(e["got"]), self.L["UI_V2_GOT_NOTE"] if e["note"] else "")
            self.eq(f"{lab} @{t} note", got, want)
        elif k == "vn":
            row = ROW[e["row"]]
            self.eq(f"{lab} @{t} screen", sorted(vis & {"d1inv", "vn", "d1book"}), ["vn"])
            got = tuple(self.get(t, f"vn.{p}") for p in ("line", "speaker", "slot_l", "slot_c", "slot_r", "focus",
                                                         "bg", "quick_off"))
            spk = self.L[row["speaker"]] if row["speaker"] and row["focus"] else ""
            want = (self.L[row["text"]], spk, row["slot_l"], row["slot_c"], row["slot_r"], float(row["focus"]),
                    row["bg"], True)
            self.eq(f"{lab} @{t} vn", got, want)
        elif k == "back":
            self.eq(f"{lab} @{t} back on the investigation", (sorted(vis & {"d1inv", "vn"}),
                                                              self.get(t, "d1inv.book_new")),
                    (["d1inv"], float(e["have_n"])))
        elif k == "remark":
            got = ("d1book" in vis, self.get(t, "d1book.remark_speaker"), self.get(t, "d1book.remark"),
                   bool(self.get(t, "d1book.remark_more")))
            self.eq(f"{lab} @{t} remark", got, (True, self.T(e["spk"]), self.T(e["line"]), e["more"]))
        elif k == "card":
            got = ([self.get(t, f"d1book.thought{i}") or "" for i in (1, 2, 3)], bool(self.get(t, "d1book.thoughts_on")),
                   [o.get("label") for o in self.get(t, "d1book.opts") or []])
            want = ([self.T(x) for x in e["thoughts"]], e["on"], [self.T(x) for x in e["opts"]])
            self.eq(f"{lab} @{t} card", got, want)
            if e["on"]:
                self.eq(f"{lab} @{t} thoughts_dy", self.get(t, "d1book.thoughts_dy"), float(e["dy"]))


def run(name: str, lang: str, ticks: int):
    events, err = cd.run(name, ".", ticks, lang)
    tr = cp.Trace(events)
    at = cm.At(tr, events)
    noise = [ln for ln in err.split("\n") if ln.strip() and not ln.startswith("render: off")]
    return at, noise


def count_shown(at, text: str) -> int:
    """How many times `text` was put up: one-line notes (a new popup_seq with that line) and remarks (remark_seq)."""
    n, last = 0, {}
    for t, p, v, _ in at.tr.ticks:
        for line, seq in (("d1inv.popup_line", "d1inv.popup_seq"), ("d1book.remark", "d1book.remark_seq")):
            key = (p.get(seq), p.get(line))
            if p.get(line) == text and last.get(seq) != key:
                n += 1
            last[seq] = key
    return n


def check_staged(name: str, info: dict, lang: str, fails: list, seen_views: set) -> None:
    at, noise = run(name, lang, info["ticks"])
    c = Checker(at, lang)
    c.bad += cf.check_settled(at)    # every screen's first visible tick is the settled one (the vn of a talk too)
    for e in info["exp"]:
        c.step(e)
        if e["kind"] == "card":
            seen_views |= {x for x in e["opts"] if x in VIEW_KEYS}
    for tid in LATE:     # the thoughts that wait: once each when the model plays them, never otherwise
        want = 1 if tid in info["shown"] else 0
        c.eq(f"{tid} played", count_shown(at, c.L[G.THOUGHT[tid]["text"]]), want)
    if noise:
        c.bad.append("stderr: " + " | ".join(noise[:5]))
    label = f"{name} [{lang}]"
    if c.bad:
        fails.append(label)
        print(f"FAIL {label}: " + "; ".join(c.bad[:20]))
    else:
        late = [x for x in info["shown"] if x in LATE]
        print(f"PASS {label}: {c.n} checks; {len(info['exp'])} steps; late thoughts {', '.join(late)}")


def check_101(info: dict, lang: str, fails: list) -> None:
    at, noise = run("d1s_inv101", lang, info["ticks"])
    c = Checker(at, lang)
    for e in info["exp"]:
        c.step(e)
    lo, hi = info["marks"]["inv"], info["marks"]["end"]
    stray = {"line2": [], "thoughts": [], "more": [], "vn": [], "views": []}
    view_texts = {c.L[k] for k in VIEW_KEYS}
    for t, p, v, _ in at.tr.ticks:
        if not lo <= t <= hi:
            continue
        if p.get("d1inv.popup_line2"):
            stray["line2"].append(t)
        if p.get("d1book.thoughts_on") or any(p.get(f"d1book.thought{i}") for i in (1, 2, 3)):
            stray["thoughts"].append(t)
        if p.get("d1book.remark_more"):
            stray["more"].append(t)
        if "vn" in v:
            stray["vn"].append(t)
    for t, opts in at.writes.get("d1book.opts", []):
        if lo <= t <= hi and any(o.get("label") in view_texts for o in opts):
            stray["views"].append(t)
    c.eq("101: none of chapter 103's writing", {k: v[:3] for k, v in stray.items() if v}, {})
    if noise:
        c.bad.append("stderr: " + " | ".join(noise[:5]))
    label = f"d1s_inv101 [{lang}]"
    if c.bad:
        fails.append(label)
        print(f"FAIL {label}: " + "; ".join(c.bad[:20]))
    else:
        print(f"PASS {label}: {c.n} checks; {len(info['exp'])} steps; nothing of chapter 103's writing")


def main() -> int:
    t0 = time.perf_counter()
    compile_game()
    tw = TempWatch().__enter__()
    fails: list[str] = []
    try:
        if subprocess.run([sys.executable, str(TESTS / "gen_d1s_inv.py")], cwd=ROOT).returncode != 0:
            raise SystemExit("gen_d1s_inv failed")
        info = json.loads((TESTS / "d1s_inv_ticks.json").read_text(encoding="utf-8"))
        for lang in LANGS:
            seen: set = set()
            check_staged("d1s_inv1", info["inv1"], lang, fails, seen)
            check_staged("d1s_inv2", info["inv2"], lang, fails, seen)
            missing = sorted(VIEW_KEYS - seen)
            if missing:
                fails.append(f"views [{lang}]")
                print(f"FAIL views [{lang}]: never shown in the new wording: {', '.join(missing)}")
            else:
                print(f"PASS views [{lang}]: all {len(VIEW_KEYS)} private views shown with new_view_text")
            check_101(info["inv101"], lang, fails)
    finally:
        pass
    tw.__exit__(None, None, None)
    if tw.leaks:
        fails.append("temp")
        print("FAIL temp: left behind: " + ", ".join(tw.leaks))
    print(f"{time.perf_counter() - t0:.0f} s")
    print("ok" if not fails else f"FAILED: {', '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
