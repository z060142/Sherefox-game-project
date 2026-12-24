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
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2 import routes_acts_lines as RL  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2.model import Loadout  # noqa: E402
from sherefox_ref.v2.routes_acts import FULL, ROUTES, Route  # noqa: E402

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


def scene_row(scene, line):
    """A scene's row by its line number (numbers may start above 1 or have gaps: design 0bbc7af)."""
    return next(r for r in DR.rows[scene] if r.line == line)


def check_step(x):
    # 16.14: no title card, no stage result line, no break requirement step (Arthur's advice when asked)
    assert x.staging[5:6] != ("card",), x
    assert not x.sys.startswith(("UI_V2_SEG_RESULT_", "UI_V2_SEG_BREAK_")), x
    if x.kind == "scene":
        row = scene_row(x.scene, x.row)
        assert x.line == row.ident or x.line in KEYS, x
        assert x.line == row.ident or x.line == row.existing_id or any(t == x.line for _, t in row.swaps), x
        assert x.staging == row.staging
    else:
        assert not x.line or x.line in KEYS, x
        assert not x.sys or x.sys in KEYS, x
    for _, v in x.args:
        for k in (v if isinstance(v, tuple) else (v,)):
            assert not k[:1].isalpha() or k in KEYS or k.startswith("SPK_"), x


PRESS = {1: "method_press", 2: "act1_press"}     # stage -> its stage_last_round scene (scene_index.csv)
VAN = {"rounds_left_4": "van_near", "rounds_left_1": "van_here"}     # the police van (design ca69901)
VANS: collections.Counter = collections.Counter()   # (scene, round, stage) -> plays
PRESSED: collections.Counter = collections.Counter()   # (stage, its limit, the round of the stage) -> press plays
RESULT_SCENES = {"method_win", "method_lose", "act1_win_cut", "act1_win_links", "act1_lose"}
OPEN_SCENES = {"act1_open", "final_open"}
BREAK_SCENES = {r.scene for r in DR.index if r.next_kind == "do" and r.next_arg == "break"}
EARLY_FILES = ("method_scenes.csv", "act1_scenes.csv")
SPECIAL: collections.Counter = collections.Counter()   # what the follow-up items need to have been seen


def check_debate(out, rounds, evs, label, claim_scenes=True):
    once = collections.Counter()
    for sc, _ in plays(out["opening"]):
        once[sc] += 1
    for x in out["opening"] + out["outro"]:
        check_step(x)
    for i, (rd, ev) in enumerate(zip(out["rounds"], evs), 1):
        # the host's line before the stage's last round is chosen (stage_last_round): its stage's press scene,
        # once per debate, only when that round is the stage's last
        s_now = rounds[i - 1][0]
        for x in rd["press"]:
            check_step(x)
        pn = [p[0] for p in plays(rd["press"])]
        ev_now = LN.round_start_event(s_now)
        want_sc = VAN.get(ev_now) or (PRESS[s_now.stage] if ev_now == "stage_last_round" else None)
        assert not set(pn) & (RESULT_SCENES | OPEN_SCENES | {"method_open"}), (label, i, pn)
        if pn:
            assert pn == [want_sc], (label, i, pn, ev_now)
            if ev_now == "stage_last_round":
                PRESSED[(s_now.stage, s_now.stage_limit, s_now.stage_round + 1)] += 1
            else:
                VANS[(pn[0], s_now.round, s_now.stage)] += 1
        else:
            assert want_sc is None or once[want_sc], (label, i, ev_now)
        for sc in pn:
            once[sc] += 1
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
            SPECIAL["act3 on a cut" if "claim_cut" in kinds else "act3 on a dismantle"] += 1
        # a do:break scene: his 周旋 / retraction line of the round does not play (system lines do)
        if set(names) & BREAK_SCENES:
            rr = next((e for e in ev if e["kind"] == "reraise"), None)
            if rr is not None:
                SPECIAL["break scene with a re-raise"] += 1
                spoken = {x.line for x in rd["steps"] if x.kind != "scene"}
                assert LN._card_line(KEYS, rr["card"], "RETRACT") not in spoken, (label, i)
                assert any(x.sys == "SYS_D01_STALL_HEAL" for x in rd["steps"]) or \
                    any(e["kind"] == "heal_void" for e in ev)
        # stage end: the result scene (no result line since 16.14), then the next opening
        if "stage_end" in kinds:
            st_ = rd["steps"]
            last_res = max(j for j, x in enumerate(st_) if x.scene in RESULT_SCENES)
            first_open = min((j for j, x in enumerate(st_) if x.scene in OPEN_SCENES), default=len(st_))
            assert last_res < first_open, (label, i)
        # an earlier stage's claim scene in the final stage
        s_before = rounds[i - 1][0]
        for n in names:
            r = DR.by_name[n]
            if s_before.in_final() and n in CLAIM_SCENES and r.file in EARLY_FILES and n not in recall_land:
                SPECIAL["earlier-stage scene in the final"] += 1
        if not claim_scenes:
            assert not [n for n in names if D.claim_level(DR.by_name[n])], (label, i, names)
        kb = next((e for e in ev if e["kind"] == "keystone_break"), None)
        if kb and kb["via"] == "dismantle" and kb["card"] == "L2" and kb["claim"] in ("01A", "06A"):
            assert "act3_dismantle_L2" in names or i > 1, (label, i, names)
    for sc, n in once.items():
        if DR.by_name.get(sc) is not None and DR.by_name[sc].once:
            assert n <= 1, (label, sc, n)
    last = rounds[-1][0] if rounds else None
    assert bool(out["outro"]) == bool(out["rounds"])
    if claim_scenes:
        REACHED.update(set(once))
    return last


def route_rounds(name):
    r, rp, d = RL.route_debate(name)
    rounds = [(rp.states[i - 1], r.rounds[i - 1][0], r.rounds[i - 1][1]) for i in range(1, len(rp.states))]
    return d, rounds, rp.events[1:]


# A forced debate (as routes_acts.py) for the keystone scene on a cut (design 9d3db8f): stage 1 held with L2 never
# said, stage 2 won by cutting L1, then 01A cuts L2 in the final stage while he is off guard. His AI does not produce
# rounds 3 and 6 (it forces the thesis in the stage's last round), so no seeded debate reaches this.
KEY_CUT = Route("key-cut", "the keystone cut in the final stage", Loadout(FULL, ("A01", "A04"), RA.NOTES), "won", (
    (RA.stall(), RA.opp(RA.AT, "F1"), None), (RA.stall(), RA.opp(RA.PR), None), (RA.stall(), RA.opp(RA.RE), None),
    (RA.stall(), RA.opp(RA.AT, "F2"), None), (RA.cut("11B"), RA.opp(RA.AT, "L1"), None),
    (RA.cut("01A"), RA.opp(RA.AT, "L2"), None), (RA.end_cut("04B"), RA.opp(RA.LAST, "K1"), None)))


def forced(route):
    rp = RA.replay(route)
    rounds = [(rp.states[i - 1], route.rounds[i - 1][0], route.rounds[i - 1][1]) for i in range(1, len(rp.states))]
    d = LN.staged_debate_steps(S.CH, RL.PICKS[route.entry], rp.events[0], rounds, [None] * len(rounds))
    return d, rounds, rp.events[1:]


@functools.lru_cache(maxsize=None)
def all_debates():
    """Every test debate once: (label, steps, rounds, events); REACHED counts the debates reaching each scene."""
    out = [(f"route {n}", *route_rounds(n)) for n in ROUTES] + [("forced key-cut", *forced(KEY_CUT))]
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
    assert len(deb) - len(ROUTES) - 1 >= 300
    assert {d["entry"] for _, d, _, _ in deb} == {"won", "lost"}


def test_follow_up_items_are_exercised():
    """Design 9d3db8f: a scene of an earlier stage plays in the final stage, the keystone scene on a dismantle and on
    a cut, and a break scene in a round where he parries (his re-raise line is not played)."""
    all_debates()
    assert SPECIAL["earlier-stage scene in the final"] > 0
    assert SPECIAL["act3 on a dismantle"] > 0 and SPECIAL["act3 on a cut"] > 0, SPECIAL
    assert SPECIAL["break scene with a re-raise"] > 0, SPECIAL


def test_switch_off_plays_no_claim_level_scene_and_changes_nothing_else():
    """claim_scenes=False: no claim-level scene; the structural scenes are the same per round; a round in which the
    switch-on playback has no claim-level scene plays the same steps apart from scene rows (their line conditions
    may read played: of a claim scene) and the cut openers' turn."""
    cases = [(n, None) for n in ROUTES] + [(c, s) for c in S.CARRY for s in range(6)]
    for carry, seed in cases:
        if seed is None:
            r, rp, _ = RL.route_debate(carry)
            rounds = [(rp.states[i - 1], r.rounds[i - 1][0], r.rounds[i - 1][1]) for i in range(1, len(rp.states))]
            tells = [None if k is None else RL.tell(*k) for k in rp.tells[1:]]
            args = (RL.PICKS[r.entry], rp.events[0], rounds, tells)
            evs = rp.events[1:]
        else:
            picks, start, rounds, tells, evs = S.debate(carry, seed, "seeker")
            args = (picks, start, rounds, tells)
        on = LN.staged_debate_steps(S.CH, *args)
        off = LN.staged_debate_steps(S.CH, *args, claim_scenes=False)
        check_debate(off, rounds, evs, f"off {carry} {seed}", claim_scenes=False)
        assert off["opening"] == on["opening"] and off["outro"] == on["outro"]
        for a, b in zip(on["rounds"], off["rounds"]):
            sa = [p[0] for p in plays(a["steps"]) if not D.claim_level(DR.by_name[p[0]])]
            sb = [p[0] for p in plays(b["steps"])]
            # with the switch on, a recall's land scene replaces the claim's line
            assert [n for n in sa] == sb, (carry, seed, sa, sb)
            if not any(D.claim_level(DR.by_name[p[0]]) for p in plays(a["steps"])):
                # the cut openers take turns per debate, so a scene that held one shifts the later turns
                def plain(st):
                    return [x for x in st if x.kind != "scene" and not x.line.startswith("SHF_D01_CUT_OPEN_")]
                assert plain(a["steps"]) == plain(b["steps"])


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


def test_fooled_value_is_his_credibility():
    """SYS_D01_FOOLED ({name}'s rebuttal whiffed, −5 → {hp}) names his credibility after the round, not hers
    (Step.args: the stall record has no hp field; the screen shows his, docs/flows.md §4.12 E3)."""
    from sherefox_ref.v2.resolve import resolve_round
    seen = 0
    for _, d, rounds, evs in all_debates():
        for (s, pa, oa), rd in zip(rounds, d["rounds"]):
            s2, _ = resolve_round(s, pa, oa)
            for st in rd["steps"]:
                if st.sys == "SYS_D01_FOOLED":
                    seen += 1
                    assert dict(st.args)["hp"] == LN._whole(s2.opp_hp)
    assert seen > 0


def test_entry_pick_shows_no_line_of_hers():
    """Scene writer's review of release 1: an observation card is a third-person note, not her speech. A right pick
    shows nothing of its own (the host's entry_answer_<n> follows at once); a wrong pick shows the card's text as the
    system caption, without a speaker, before entry_wrong. The step stays as the pick's marker (args: the card)."""
    from sherefox_ref.v2.model import initial_state
    from sherefox_ref.v2.resolve import debate_start_events
    for picks in S.PICKS:
        s0 = initial_state(RA.ROUTES["1"].loadout, S.CH, S.entry_result(picks))
        steps, _ = LN.staged_opening(S.CH, picks, debate_start_events(s0), LN.Memo())
        marks = [j for j, x in enumerate(steps) if x.kind == "pick"]
        assert marks
        for j in marks:
            x = steps[j]
            key = dict(x.args)["card"]
            assert not x.who and not x.line, x
            nxt = steps[j + 1]
            assert nxt.kind == "scene"
            if x.sys:
                assert x.sys == key and nxt.scene == "entry_wrong", (picks, x, nxt)
            else:
                assert nxt.scene.startswith("entry_answer_"), (picks, x, nxt)
        assert any(steps[j].sys for j in marks) == any(p != r for p, r in zip(picks, ("ENT1", "ENT2", "ENT3")))


def test_excuse_flags_follow_played_lines():
    """Scene writer's review of release 1: an excuse flag is set by the flagged line being played (a scene row's key
    after swaps, or a default line that was not replaced) or by the flagged scene having played, never by the claim
    event alone: each flag's round is the first non-held round of the debate whose steps play such a line or scene
    (none: the flag stays unset), with the claim scenes on and off."""
    def first_round(d, evs, f):
        for i, (rd, ev) in enumerate(zip(d["rounds"], evs), 1):
            if any(e["kind"] in ("claim_noted", "claim_blocked") for e in ev):
                continue
            if any(x.line in f.lines for x in rd["steps"]) or any(sc in f.scenes for sc, _ in plays(rd["steps"])):
                return i
        return 0
    cases = []
    for name in ROUTES:
        r, rp, _ = RL.route_debate(name)
        rounds = [(rp.states[i - 1], r.rounds[i - 1][0], r.rounds[i - 1][1]) for i in range(1, len(rp.states))]
        cases.append((f"route {name}", (RL.PICKS[r.entry], rp.events[0], rounds, [None] * len(rounds)), rp.events[1:]))
    for carry in S.CARRY:
        for seed in range(8):
            picks, start, rounds, tells, evs = S.debate(carry, seed, "seeker")
            cases.append((f"seeker {carry} {seed}", (picks, start, rounds, tells), evs))
    n = 0
    for label, args, evs in cases:
        for on in (True, False):
            dd = LN.staged_debate_steps(S.CH, *args, claim_scenes=on)
            for i, f in enumerate(D.FLAGS):
                assert dd["memo"].drama.flags[i] == first_round(dd, evs, f), (label, on, f.name)
                n += dd["memo"].drama.flags[i] > 0
    assert n > 0


def test_stage_last_round_plays_once_per_stage_at_its_last_round():
    """Design 0bbc7af (16.14): method_press / act1_press play when the last round of stage 1 / 2 begins, before the
    player chooses, once per debate each (check_debate: exactly then); stage 1 with 2 rounds (entry lost) at its round
    2, with 3 rounds at round 3; never in the final stage; not when the stage ended before its last round."""
    deb = all_debates()
    assert {k for k in PRESSED} == {(1, 2, 2), (1, 3, 3), (2, 3, 3)}, PRESSED
    early = 0
    for label, d, rounds, evs in deb:
        names = [p[0] for rd in d["rounds"] for p in plays(rd["press"])]
        assert len(names) == len(set(names)), label
        for st, sc in PRESS.items():
            reached_last = any(s.stage == st and LN.press_due(s) for s, _, _ in rounds)
            assert (sc in names) == reached_last, (label, sc)
            if not reached_last and any(s.stage > st for s, _, _ in rounds):
                early += 1          # the stage ended early (its thesis knocked down): no press
    assert early > 0


def test_system_line_numbers_are_whole():
    """Staged system lines show credibility and damage as whole numbers (half up, never below 0), like the gauges."""
    import re
    seen = 0
    for _, d, _, _ in all_debates():
        for rd in d["rounds"]:
            for st in rd["steps"]:
                for k, v in st.args:
                    if isinstance(v, str) and re.fullmatch(r"-?[\d.]+", v):
                        assert re.fullmatch(r"\d+", v), (st, k, v)
                        seen += 1
    assert seen > 0
    assert (LN._whole(137.38), LN._whole(20.5), LN._whole(20.49), LN._whole(-3.2)) == ("137", "21", "20", "0")


def test_advice():
    """16.14: Arthur's advice (the ask-Arthur button): the goal in stages 1..N, the break requirement in the final."""
    seen = set()
    for _, d, rounds, _ in all_debates():
        for s, _, _ in rounds:
            k, a = LN.advice(s)
            if s.in_final():
                assert k.startswith("UI_V2_SEG_BREAK_") and (k != "UI_V2_SEG_BREAK_SOME" or dict(a)["n"].isdigit())
                # design eb46710: while the break-ready banner is up, BREAK_READY replaces BREAK_ALL / BREAK_SOME
                assert (k == "UI_V2_SEG_BREAK_READY") == LN.break_ready(s), (k, s.round)
            else:
                assert (k, a) == ("UI_V2_SEG_GOAL", ())
            seen.add(k)
    assert seen == {"UI_V2_SEG_GOAL", "UI_V2_SEG_BREAK_ALL", "UI_V2_SEG_BREAK_SOME", "UI_V2_SEG_BREAK_NONE",
                    "UI_V2_SEG_BREAK_READY"}, seen


def test_police_van_at_four_and_one_rounds_left():
    """Design ca69901: van_near when the round with 4 rounds left (that round included) begins, van_here when the last
    one begins (from the data's limit: rounds 13 and 16 of 16), once each, in whatever stage (the final included);
    a debate over before round 13 shows neither; check_debate: exactly then."""
    deb = all_debates()
    lim = S.CH.max_rounds
    assert {(sc, r) for sc, r, _ in VANS} == {("van_near", lim - 3), ("van_here", lim)}, VANS
    short = 0
    for label, d, rounds, evs in deb:
        names = [p[0] for rd in d["rounds"] for p in plays(rd["press"])]
        assert names.count("van_near") <= 1 and names.count("van_here") <= 1, label
        last = rounds[-1][0].round
        assert ("van_near" in names) == (last >= lim - 3), (label, last)
        assert ("van_here" in names) == (last >= lim), (label, last)
        if last <= lim - 4:
            short += 1
    assert short > 0          # debates that end by round 12 never show either


def _round_start(s, **kw):
    """press_steps on a copy of s with fields set (a fresh drama state in s's stage)."""
    import copy
    s2 = copy.deepcopy(s)
    for k, v in kw.items():
        setattr(s2, k, v)
    memo = LN.Memo()
    memo.drama = D.new_state(DR)
    memo.drama.stage = s2.stage
    return LN.round_start_event(s2), [p[0] for p in plays(LN.press_steps(s2, memo))]


def test_police_van_wins_over_the_stage_last_round_and_follows_an_opening():
    """A round that is a stage's last and has 4 or 1 rounds left plays only the van; a round right after a stage's
    opening (in the playback before it) plays the van after that opening (press after the previous round's steps)."""
    lim = S.CH.max_rounds
    s = next(s for _, d, rounds, _ in all_debates() for s, _, _ in rounds if LN.press_due(s))
    assert _round_start(s) == ("stage_last_round", [PRESS[s.stage]])
    assert _round_start(s, round=lim - 3) == ("rounds_left_4", ["van_near"])
    assert _round_start(s, round=lim) == ("rounds_left_1", ["van_here"])
    # just after an opening: the stage's first round (stage_round 0, its opening in the playback before it), the
    # final stage included: the van plays after that opening (the press list follows the previous round's steps and
    # never holds an opening: check_debate)
    seen = 0
    for _, d, rounds, _ in all_debates():
        for j, (s, _, _) in enumerate(rounds):
            if j and s.stage_round == 0 and any(st.scene in OPEN_SCENES for st in d["rounds"][j - 1]["steps"]):
                assert _round_start(s, round=lim - 3) == ("rounds_left_4", ["van_near"])
                seen += 1
    assert seen > 0
