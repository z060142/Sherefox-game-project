"""The staged debate's playback (lines.py staged mode, docs/debate-drama-v2.md) over the eight routes of
routes_acts.py and 360 seeded debates (three players x six carry sets x 20 seeds, entry won and lost):

* every step names an existing string id or an existing scene row;
* a scene marked once plays at most once; never two land / cut scenes in one round (the recall's land scene at a
  stage opening is not the round's); a noted / refused round plays no witness scene;
* the events and the scenes agree (noted -> deflect_<stage>, refused -> deflect_full / past, stage_end -> a result
  scene, recall_land -> recall, round_limit -> a timeout scene, the keystone scene <-> the keystone break);
* every scene of the index is reached at least once (UNREACHABLE lists the exceptions with the reason);
* ref/routes_acts_lines.md is current.
"""

import collections
import functools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import drama_sim as S  # noqa: E402

from sherefox_ref.v2 import drama as D  # noqa: E402
from sherefox_ref.v2 import routes_acts_lines as RL  # noqa: E402
from sherefox_ref.v2.routes_acts import ROUTES  # noqa: E402

DR = D.load()
KEYS = DR.keys
PLAYERS = ("bot", "random", "seeker")
SEEDS = 20
CLAIM_SCENES = {r.scene for r in DR.index if r.kind == "scene" and set(r.events) & set(D.CLAIM_EVENTS)}
UNREACHABLE: dict = {}   # scene -> why no test debate reaches it (none at present)
REACHED: collections.Counter = collections.Counter()


def plays(steps):
    """[(scene, [rows])]: maximal runs of rows of one scene."""
    out = []
    for x in steps:
        if x.kind != "scene":
            out.append(("", []))
            continue
        if out and out[-1][0] == x.scene and out[-1][1][-1] < x.row:
            out[-1][1].append(x.row)
        else:
            out.append((x.scene, [x.row]))
    return [p for p in out if p[0]]


def check_step(x):
    if x.kind == "scene":
        row = DR.rows[x.scene][x.row - 1]
        assert x.line == row.ident or x.line in KEYS, x
        assert x.line == row.ident or x.line == row.existing_id or any(t == x.line for _, t in row.swaps), x
        assert x.staging == row.staging
    else:
        assert not x.line or x.line in KEYS, x
        assert not x.sys or x.sys in KEYS, x
    for _, v in x.args:
        for k in (v if isinstance(v, tuple) else (v,)):
            assert not k[:1].isalpha() or k in KEYS or k.startswith("SPK_"), x


def check_debate(out, rounds, evs, label):
    once = collections.Counter()
    for sc, _ in plays(out["opening"]):
        once[sc] += 1
    for x in out["opening"] + out["outro"]:
        check_step(x)
    for i, (rd, ev) in enumerate(zip(out["rounds"], evs), 1):
        kinds = [e["kind"] for e in ev]
        ps = plays(rd["steps"])
        names = [p[0] for p in ps]
        for x in rd["steps"]:
            check_step(x)
        for sc in names:
            once[sc] += 1
        # the recall's land scene follows the recall (or the opening when the recall scene is not there)
        recall_land = {names[j + 1] for j, n in enumerate(names[:-1]) if n == "recall"}
        claim_plays = [n for n in names if n in CLAIM_SCENES and n not in recall_land]
        assert len(claim_plays) <= 1, (label, i, names)
        held = "claim_noted" in kinds or "claim_blocked" in kinds
        if held:
            assert not claim_plays, (label, i, names)
            if "claim_noted" in kinds:
                e = next(e for e in ev if e["kind"] == "claim_noted")
                assert names[0] == {1: "deflect_method", 2: "deflect_opp"}[e["stage"]], (label, i, names)
            else:
                e = next(e for e in ev if e["kind"] == "claim_blocked")
                want = "deflect_past" if e["reason"] == "past" else "deflect_full"
                assert names[0] == want, (label, i, names)
        if "stage_end" in kinds:
            assert {"method_win", "method_lose", "act1_win_cut", "act1_win_links", "act1_lose"} & set(names)
        if "recall_land" in kinds:
            assert "recall" in names, (label, i, names)
        if "round_limit" in kinds:
            assert {"timeout_win", "timeout_lose"} & set(names)
            assert not any(x.sys == "UI_V2_TIME_UP" for x in rd["steps"])
        if "act3_dismantle_L2" in names:
            assert "keystone_break" in kinds
        kb = next((e for e in ev if e["kind"] == "keystone_break"), None)
        if kb and kb["via"] == "dismantle" and kb["card"] == "L2" and kb["claim"] in ("01A", "06A"):
            assert "act3_dismantle_L2" in names or i > 1, (label, i, names)
    for sc, n in once.items():
        if DR.by_name.get(sc) is not None and DR.by_name[sc].once:
            assert n <= 1, (label, sc, n)
    last = rounds[-1][0] if rounds else None
    assert bool(out["outro"]) == bool(out["rounds"])
    REACHED.update(set(once))
    return last


def route_rounds(name):
    r, rp, d = RL.route_debate(name)
    rounds = [(rp.states[i - 1], r.rounds[i - 1][0], r.rounds[i - 1][1]) for i in range(1, len(rp.states))]
    return d, rounds, rp.events[1:]


@functools.lru_cache(maxsize=None)
def all_debates():
    """Every test debate once: (label, steps, rounds, events); REACHED counts the debates reaching each scene."""
    out = [(f"route {n}", *route_rounds(n)) for n in ROUTES]
    for player in PLAYERS:
        for carry in S.CARRY:
            for seed in range(SEEDS):
                out.append((f"{player} {carry} {seed}", *S.run(carry, seed, player)))
    for label, d, rounds, evs in out:
        check_debate(d, rounds, evs, label)
    return out


@pytest.mark.parametrize("name", list(ROUTES))
def test_routes(name):
    check_debate(*route_rounds(name), f"route {name}")


def test_seeded_debates():
    deb = all_debates()
    assert len(deb) - len(ROUTES) >= 300
    assert {d["entry"] for _, d, _, _ in deb} == {"won", "lost"}


def test_every_scene_is_reached():
    all_debates()
    missing = [r.scene for r in DR.index if REACHED[r.scene] == 0 and r.scene not in UNREACHABLE]
    assert not missing, missing
    assert not [sc for sc in UNREACHABLE if REACHED[sc]]


def reach_table() -> list[tuple[str, int]]:
    all_debates()
    return [(r.scene, REACHED[r.scene]) for r in DR.index]


def test_routes_lines_md_is_current():
    path = Path(__file__).resolve().parents[1] / "routes_acts_lines.md"
    assert path.read_text(encoding="utf-8") == RL.markdown(), \
        "regenerate: uv run python -m sherefox_ref.v2.routes_acts_lines routes_acts_lines.md"


def test_doc_condition_table():
    """docs/debate-drama-v2.md §2.2 lists every condition of the data with its DNF, numbered as flow_tables()."""
    doc = (Path(__file__).resolve().parents[2] / "docs" / "debate-drama-v2.md").read_text(encoding="utf-8")
    rows = {}
    for ln in doc.splitlines():
        ln = ln.replace("\\|", "\u0001")
        cells = [c.strip().replace("\u0001", "|") for c in ln.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[0].isdigit() and cells[1].startswith("`"):
            rows[int(cells[0])] = (cells[1].strip("`"), cells[2])
    t = D.flow_tables()
    names = {r.scene: r.no for r in DR.index}
    want = {i: (txt, D.dnf_text(D.parse_cond(txt, names))) for i, txt in t["cond_text"].items()}
    assert rows == want
