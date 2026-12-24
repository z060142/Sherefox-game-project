# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Replay the staged debate recordings (tests/gen_d1s_play.py) headless and check what the d1sdebate screen shows
against the oracle (docs/flows.md §4.16, docs/debate-drama-v2.md, ref lines.staged_opening / round_steps /
staged_outro with the claim scenes on, gen_d1s_play.CLAIM_SCENES; tests/README.md):

1. steps: every playback step and scene row, in order, from S07 L001 to the last line after the debate: speaker,
   text (the staged key: tools/d1s_strings.py), system line with its numbers (the oracle's args; whole numbers, no
   decimal point), scene rows' figures and Cedric's face, the round's big words and seals, the tell's lines; the
   host's line before a stage's last round (ref lines.press_steps, stage_last_round) after the playback before it;
   no title card ever (ui#cutin card_seq never changes), no stage result line;
2. per round, on the choosing screen just before the lock: the topic line (the header's only line; 16.14), his
   thesis, the notebook (a "done" line per finished topic, the pending claim with its topic), the picker's table /
   bag groups with their flags and the claims of the chosen evidence, the warning of the claim about to be locked and
   of another bag claim (where one exists; {topic} filled), the break-ready banner (§16.7), the damage preview (none
   for a claim that will be noted or refused), the credibility gauges as whole numbers; no advice of Arthur's before
   the ask button, his advice (ref lines.advice) in his box after it;
3. the wait: one advance click = one text step, the records with numbers only go on by themselves, the ▶ only when
   a step waits; no input -> the same text 15 s later; the advance input does nothing while the entry's cards are
   offered (no ▶ then);
4. the result overlay (outcome, grade, rounds, one row per topic as the notebook says it) and 回到標題 back to the
   title;
5. the first visible tick of a debate (and of a second one in the same run) shows nothing of a debate before; the
   topic line is there from stage 1's opening scene on; the board declares none of the removed stage ports and no
   port text of the screen says a stage's number or name (STAGE_WORDS);
6. coverage: every scene the oracle reaches (the eight routes, the forced key-cut debate and the 360 seeded debates of
   ref/tests/test_v2_drama_lines.py) is played by some checked recording (the coverage routes c1..c5 of
   gen_d1s_play.COVER fill what the routes and the bot run leave).
No `warning:` / `error:` line on stderr. Writes nothing but the regenerated recordings and harness copies.

Usage (from the project root):
    uv run tests/check_d1s_play.py [--only ROUTE,...] [--no-gen]
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
sys.path.insert(0, str(ROOT / "ref" / "tests"))
import check_d1_m3 as M3  # noqa: E402
import check_d1_play as D1  # noqa: E402
import check_debate_v2 as CV  # noqa: E402
import check_playthrough as cp  # noqa: E402
import d1s_strings as DS  # noqa: E402
import gen_d1s_play as G  # noqa: E402
from tempwatch import TempWatch  # noqa: E402
from xt_cli import compile_game  # noqa: E402
from sherefox_ref.v2 import known as K  # noqa: E402
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402
from sherefox_ref.v2.model import PA, RES_HELD, RES_WON_LINKS, RES_WON_THESIS  # noqa: E402
from sherefox_ref.v2.resolve import debate_start_events, resolve_round  # noqa: E402

UI = "d1sdebate"
S = D1.S
CH = G.CH
A = CH.acts
PEOPLE = {"Sherefox": "sherefox", "塞德里克": "cedric", "海德太太": "mrs_hyde", "巴斯克維爾": "baskerville", "亞瑟": "arthur",
          "艾琳": "irene", "瑪莎": "martha", "布里格斯": "briggs", "": ""}
FACES = {"鎮定": 0, "不安": 1, "被逼到角落": 2, "動怒": 3, "罪惡感": 4, "": 0}
COUNT = {"steps": 0, "rows": 0, "cards": 0, "rounds": 0, "warn": 0, "warnB": 0, "clicks": 0, "nums": 0, "pv": 0, "ask": 0, "pview": 0,
         "press": 0, "askReady": 0, "floats": 0}
# 16.14: what the screen never says (a stage's number or name, its rounds, the score, the entry's design name), zh-TW
# and English; designer-owned scene lines are checked too (none says it at design 0bbc7af)
STAGE_WORDS = re.compile(r"第 ?\d+ ?段|這一段|已贏|決勝|進入事態|翻案|指認|定罪|Part \d|Parts won|This part|Final:|"
                         r"Setting the Stage|Clearing His Name|Naming the Culprit|Proving It")
# ... and the masthead's round count (design 771a88e; the result overlay keeps res_rounds)
REMOVED_PORTS = ("seg_title", "seg_round_text", "seg_score", "seg_r1", "seg_r2", "seg_goal", "seg_links", "res_score",
                 "round_text")
PLAYED: set = set()      # scenes whose rows a passing step check saw


def P(name: str) -> str:
    return f"{UI}.{name}"


def sk(key: str) -> str:
    """The key the staged screen shows for an oracle string id (scene rows: their own key)."""
    if not key:
        return ""
    if ":" in key:
        scene, line = key.rsplit(":", 1)
        return DS.scene_text_key(scene, int(line))
    return DS.staged_key(key)


def val(lang: str, v) -> str:
    if isinstance(v, tuple):
        return S[lang]["UI_TAG_SEP"].join(S[lang][sk(x)] for x in v)
    if isinstance(v, str) and v in S[lang] or isinstance(v, str) and sk(v) in S[lang]:
        return S[lang][sk(v)]
    return str(v)


NUMBER = re.compile(r"-?\d+(\.\d+)?")


def render(lang: str, key: str, args: tuple):
    """The text of `key` with the oracle's values: (regex, expected numbers). A placeholder the oracle gives no value
    for matches anything; a number matches within 0.01 (the oracle rounds with Python's round, the screen half up:
    20.625 -> 20.62 / 20.63)."""
    if not key:
        return re.compile("^$"), []
    tpl = S[lang][sk(key)].replace("{name}", S[lang]["SPK_D01_CEDRIC"])
    vals = dict(args)
    rx, nums = "", []
    for part in re.split(r"(\{[a-z_]+\})", tpl):
        m = re.fullmatch(r"\{([a-z_]+)\}", part)
        if not m:
            rx += re.escape(part)
        elif m.group(1) not in vals:
            rx += ".*"
        elif isinstance(vals[m.group(1)], str) and NUMBER.fullmatch(vals[m.group(1)]):
            rx += r"(-?\d+(?:\.\d+)?)"
            nums.append(float(vals[m.group(1)]))
        else:
            rx += re.escape(val(lang, vals[m.group(1)]))
    return re.compile("^" + rx + "$", re.S), nums


def text_ok(lang: str, key: str, args: tuple, text: str) -> bool:
    rx, nums = render(lang, key, args)
    m = rx.match(text)
    return bool(m) and all(abs(float(g) - w) <= 0.0101 for g, w in zip(m.groups(), nums))


def run(name: str, game: str, ticks: int, lang: str):
    events, err = D1.run(name, game, ticks, lang)
    return M3.At(cp.Trace(events), events), err


# ------------------------------------------------------------------------------------------------ the steps

def ui_events(at, lo: int, hi: int) -> list[tuple[int, str, dict]]:
    """('text', ports) at every playback step / scene row with text, ('card', ports) at every title card (there must
    be none since 16.14)."""
    out = []
    for t, p, v, c in at.tr.ticks:
        if not lo <= t < hi:
            continue
        if "cutin.card_seq" in c:
            out.append((t, "card", p))
        if P("line_seq") in c and (p.get(P("speech")) or p.get(P("sys_line"))):
            out.append((t, "text", p))
    return out


def decimals(lang: str, key: str, args: tuple, text: str) -> list[str]:
    """The numbers the oracle fills into `key` as the screen shows them, those with a decimal point (none allowed)."""
    rx, nums = render(lang, key, args)
    m = rx.match(text)
    return [g for g in (m.groups() if m else ()) if "." in g]


def step_problem(lang: str, st, kind: str, p: dict) -> str | None:
    if kind == "card":
        return f"a title card {p.get('cutin.card_no')!r} {p.get('cutin.card_title')!r} (16.14: none)"
    who = S[lang][st.who] if st.who else ""
    if st.line and p.get(P("speech_who"), "") != who:
        return f"speaker {p.get(P('speech_who'))!r} (want {st.who or '-'})"
    if not text_ok(lang, st.line, st.args, p.get(P("speech"), "")):
        return f"line {p.get(P('speech'))!r} (want {st.line})"
    if not text_ok(lang, st.sys, st.args, p.get(P("sys_line"), "")):
        return f"system line {p.get(P('sys_line'))!r} (want {st.sys} {st.args})"
    dec = decimals(lang, st.sys, st.args, p.get(P("sys_line"), ""))
    if dec:
        return f"system line {p.get(P('sys_line'))!r}: decimals {dec} (whole numbers on the staged screen)"
    if st.sys and any(re.fullmatch(r"\d+", str(v)) for _, v in st.args):
        COUNT["nums"] += 1
    if st.kind == "scene":
        left, center, right, face = st.staging[:4]
        got = (p.get(P("st_l")), p.get(P("st_c")), p.get(P("st_r")))
        if got != (PEOPLE[left], PEOPLE[center], PEOPLE[right]):
            return f"figures {got} (want {left}, {center}, {right})"
        if right and p.get(P("face")) != float(FACES[face]):
            return f"face {p.get(P('face'))} (want {face})"
        COUNT["rows"] += 1
    return None


def check_steps(at, label: str, lang: str, want: list, lo: int, hi: int) -> list[str]:
    want = [st for st in want if G.shown(st)]
    got = ui_events(at, lo, hi)
    bad = []
    for i, st in enumerate(want):
        if i >= len(got):
            return [f"{label}: step {i + 1} of {len(want)} not shown (want {st.who}:{st.line}|{st.sys})"]
        t, kind, p = got[i]
        pr = step_problem(lang, st, kind, p)
        if pr:
            return [f"{label}: step {i + 1} of {len(want)} at t={t}: {pr}"]
        COUNT["steps"] += 1
    if len(got) > len(want):
        t, kind, p = got[len(want)]
        bad.append(f"{label}: {len(got) - len(want)} step(s) more than the oracle's, first at t={t}: {kind} "
                   f"{p.get(P('speech'))!r} {p.get(P('sys_line'))!r}")
    if not bad:
        PLAYED.update(st.scene for st in want if st.kind == "scene")
    return bad


def cutins(at, lo: int, hi: int, lang: str) -> list:
    out = []
    for t, p, v, c in at.tr.ticks:
        if lo <= t < hi:
            if "cutin.big_seq" in c:
                out.append(("big", p.get("cutin.big")))
            if "cutin.stamp_seq" in c:
                out.append(("stamp", p.get("cutin.stamp"), p.get("cutin.stamp_text")))
    return out


# ------------------------------------------------------------------------------------------------ the choosing screen

def topic(lang: str, st: int) -> str:
    return S[lang][f"UI_V2_SEG_D01_TOPIC_{st}"]


def fill(lang: str, key: str, **kw) -> str:
    out = S[lang][key] if "name" in kw else S[lang][key].replace("{name}", S[lang]["SPK_D01_CEDRIC"])
    for k, v in kw.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def done_line(lang: str, s, i: int) -> str:
    """Topic i's line once it has ended (16.14: the notebook and the result overlay): who was right on it."""
    r = s.stage_result[i - 1]
    if r not in (RES_WON_THESIS, RES_WON_LINKS, RES_HELD):
        return ""
    return fill(lang, "UI_V2_SEG_NOTE_DONE_LOSE" if r == RES_HELD else "UI_V2_SEG_NOTE_DONE_WIN", topic=topic(lang, i))


def header(lang: str, s) -> dict:
    """The topic line, thesis and notebook for the round about to be chosen (ref state s)."""
    th = s.stage_thesis()
    note = s.note
    done = [done_line(lang, s, i) for i in range(1, A.n + 1)]
    if note:
        nt = fill(lang, "UI_V2_SEG_NOTE_ITEM", claim=S[lang][sk(f"CLM_D01_{note}")],
                  topic=topic(lang, K.claim_stage(CH, note)))
    else:
        nt = "" if any(done) else fill(lang, "UI_V2_SEG_NOTE_EMPTY")
    ready = LN.break_ready(s)      # the banner by §16.7 (the advice reads the same condition: lines.advice)
    out = {
        "seg_topic": fill(lang, "UI_V2_SEG_TOPIC", topic=topic(lang, s.stage)),
        "thesis_label": S[lang][f"CARD_D01_{th}"] if th else "",
        "thesis_state": float(s.thesis[s.stage - 1]),
        "note_text": nt, "note_on": bool(note), "ronpa_ready": bool(ready),
    }
    for i in range(1, A.n + 1):
        out[f"note_done{i}"] = done[i - 1]
    return out


def advice_text(lang: str, s) -> str:
    """Arthur's advice when asked (ref lines.advice)."""
    k, a = LN.advice(s)
    return fill(lang, k, **dict(a))


def advice_slots(hint: list) -> int:
    """The slot of the tell lines' box his advice takes (staged_ports advSlot): his own line's (the last one), else
    the first free one."""
    if len(hint) > 1 and hint[1][0] == "SPK_ARTHUR":
        return 2
    if hint and hint[0][0] == "SPK_ARTHUR" or not hint:
        return 1
    return 2


def warning(lang: str, s, act: int, claim: str) -> tuple[str, float]:
    """The pre-lock warning for `claim` used with action `act` (ref known.source_of)."""
    if act not in (1, 2, 3):
        return "", 0.0
    kind = {1: PA.ARGUE, 2: PA.INTERCEPT, 3: PA.DISMANTLE}[act]
    from sherefox_ref.v2.model import PlayerAction
    src = K.source_of(s, PlayerAction(kind, claim))
    if src == "noted":
        txt = fill(lang, "UI_V2_SEG_WARN_NOTE", topic=topic(lang, K.claim_stage(CH, claim)))
        if CH.claims[claim].psych_card:
            txt += fill(lang, "UI_V2_SEG_WARN_NOTE_PSYCH")
        return txt, 1.0
    if src == "blocked_noted":
        return fill(lang, "UI_V2_SEG_WARN_NOTED"), 2.0
    if src == "blocked_past":
        return fill(lang, "UI_V2_SEG_WARN_PAST"), 2.0
    return "", 0.0


def lists(s, ev: str, claim: str) -> dict:
    """ev_table / ev_bag (ids, exhibit, src) and the chosen evidence's claim ids."""
    table, bag, claims = G.picker(s)
    from sherefox_ref.v2.model import PlayerAction
    src = {}
    for e in bag:
        c = claims[e][0]
        x = K.source_of(s, PlayerAction(PA.ARGUE, c))
        src[e] = 1.0 if x == "noted" else 2.0
    host = {e for e, ed in CH.evidence.items() if ed.on_table}
    return {"table": [(e, e in host, e == ev) for e in table], "bag": [(e, src[e], e == ev) for e in bag],
            "claims": claims.get(ev, [])}


def check_choosing(at, label: str, lang: str, s, pa, n: int, marks: dict, views: dict | None = None) -> list[str]:
    bad = []
    t = marks[f"chosen{n}"]
    want = header(lang, s)
    for k, v in want.items():
        got = at.get(t, P(k))
        if got != v:
            bad.append(f"{label} R{n}: {k} = {got!r} (want {v!r})")
    act = G.gd.PA_ACT[pa.kind]
    claim = f"CATCH:{s.catch_card}" if pa.claim == "CATCH" else pa.claim
    # the credibility gauges: whole numbers, rounded half up (the system lines keep the oracle's two decimals)
    for port, v in (("hp_me", s.player_hp), ("hp_opp", s.opp_hp)):
        if at.get(t, P(port)) != float(max(0, int(v + 0.5))):
            bad.append(f"{label} R{n}: {port} = {at.get(t, P(port))!r} (want {v} as a whole number)")
    # the damage preview: as the unstaged screen (ref preview.preview), none for a claim that will be noted / refused
    pv = preview_want(lang, s, act, claim)
    if (at.get(t, P("preview_text")) or "") != pv:
        bad.append(f"{label} R{n}: preview_text {at.get(t, P('preview_text'))!r} (want {pv!r})")
    COUNT["pv"] += 1
    if claim:
        wt, wk = warning(lang, s, act, claim)
        got = (at.get(t, P("warn_text")), at.get(t, P("warn_kind")))
        if got != (wt, wk):
            bad.append(f"{label} R{n}: warning {got} (want {(wt, wk)})")
        COUNT["warn"] += 1
        ev = G.ev_of(s, claim)
        lw = lists(s, ev, claim)
        tab = at.get(t, P("ev_table")) or []
        bag = at.get(t, P("ev_bag")) or []
        cls = at.get(t, P("claims")) or []
        if [(r["id"], r["exhibit"], r["sel"]) for r in tab] != lw["table"]:
            bad.append(f"{label} R{n}: ev_table {[(r['id'], r['exhibit'], r['sel']) for r in tab]} (want {lw['table']})")
        if [(r["id"], r["src"], r["sel"]) for r in bag] != lw["bag"]:
            bad.append(f"{label} R{n}: ev_bag {[(r['id'], r['src'], r['sel']) for r in bag]} (want {lw['bag']})")
        if [r["id"] for r in cls] != lw["claims"]:
            bad.append(f"{label} R{n}: claims {[r['id'] for r in cls]} (want {lw['claims']})")
        sel = [r["id"] for r in cls if r["sel"]]
        if sel != [claim]:
            bad.append(f"{label} R{n}: the claim selected {sel} (want {claim})")
        # the private view (d1PrivNote): the picker starts on it when the evidence is chosen and the action may use it
        # (in this round's list; for argue not standing), as on chapter 101's screen; no view: nothing chosen
        if f"evpick{n}" in marks:
            pv = (views or {}).get(ev)
            v = next((x for x in K.claim_list(s) if x.id == pv), None)
            want_pv = [pv] if v is not None and act in (1, 2, 3, 5, 7) and (act != 1 or not v.standing) else []
            cls_p = at.get(marks[f"evpick{n}"], P("claims")) or []
            got_pv = [r["id"] for r in cls_p if r["sel"]]
            if got_pv != want_pv:
                bad.append(f"{label} R{n}: after choosing {ev} the claim selected {got_pv} (private view "
                           f"{pv!r}: want {want_pv})")
            COUNT["pview"] += bool(want_pv)
    if f"warnB{n}" in marks:
        tb, cb = marks[f"warnB{n}"], marks[f"warnBclaim{n}"]
        wt, wk = warning(lang, s, act, cb)
        got = (at.get(tb, P("warn_text")), at.get(tb, P("warn_kind")))
        if got != (wt, wk):
            bad.append(f"{label} R{n}: warning for the bag claim {cb} {got} (want {(wt, wk)})")
        pv = preview_want(lang, s, act, cb)
        if (at.get(tb, P("preview_text")) or "") != pv:
            bad.append(f"{label} R{n}: preview for the bag claim {cb} {at.get(tb, P('preview_text'))!r} (want {pv!r})")
        COUNT["warnB"] += 1
    return bad


def preview_want(lang: str, s, act: int, claim: str) -> str:
    """preview_text: D1.e8_preview (ref preview.preview) as a whole number (ref lines._whole, as the staged system
    lines), but empty for a claim whose source is not the table (it will be noted or refused: ref known.source_of)."""
    from sherefox_ref.v2.model import PlayerAction
    from sherefox_ref.v2.preview import preview
    if act == 1 and claim and K.source_of(s, PlayerAction(PA.ARGUE, claim)) not in ("table", None):
        return ""
    if act != 1 or not claim or s.endgame or s.player_locked or s.outcome:
        return ""
    v = preview(s, D1.e8_claim(s, claim))
    return "" if v is None else D1.render(lang, "UI_V2_DMG_PREVIEW", {"n": LN._whole(v)})


def floats_want(s, ev: list) -> tuple[list[str], list[str]]:
    """The floating numbers of a round's playback (his, hers), in order, from the oracle's records (ref
    lines.records): a damage −{dmg}, his recovery + the change of the whole numbers its line shows; whole numbers
    (ref lines._whole, as the staged system lines)."""
    opp, me = [], []
    for r in LN.records(ev, s):
        if r["k"] == "oDmg":
            opp.append("−" + LN._whole(r["amount"]))
        elif r["k"] == "oHeal":
            opp.append("+" + str(int(LN._whole(r["after"])) - int(LN._whole(r["before"]))))
        elif r["k"] == "pDmg":
            me.append("−" + LN._whole(r["amount"]))
    return opp, me


def floats_shown(at, lo: int, hi: int) -> tuple[list[str], list[str]]:
    """The floating numbers shown in ticks lo..hi-1 (his, hers): float_opp / float_me when its _seq changes."""
    opp, me = [], []
    for t, p, v, c in at.tr.ticks:
        if not lo <= t < hi:
            continue
        if P("float_opp_seq") in c:
            opp.append(p.get(P("float_opp")))
        if P("float_me_seq") in c:
            me.append(p.get(P("float_me")))
    return opp, me


# ------------------------------------------------------------------------------------------------ the wait

MARKS = None


def board_marks():
    """The ▶ of the imported d1sdebate UI with their bind:display chains (check_d1_play.board_marks on d1sdebate)."""
    src = (ROOT / "ui" / "project" / UI / f"{UI}.xt").read_text(encoding="utf-8")
    body = src[src.index(f'<div id="{UI}"'):]
    stack, out = [], []
    for m in re.finditer(r"<(/?)([\w-]+)((?:[^>\"']|\"[^\"]*\"|'[^']*')*?)(/?)>([^<]*)", body):
        close, tag, attrs, selfc, text = m.groups()
        if close:
            if stack:
                stack.pop()
            if not stack:
                break
            continue
        nid = re.search(r'\bid="([^"]*)"', attrs)
        disp = re.search(r'bind:display="([^"]*)"', attrs)
        node = (nid.group(1) if nid else tag, disp.group(1) if disp else "")
        if text.strip() == "▶":
            out.append((node[0], [d for _, d in stack + [node] if d]))
        if not selfc:
            stack.append(node)
    return out


def holds(expr: str, ports: dict) -> bool:
    neg = False
    e = expr.strip()
    if e.endswith("| not"):
        neg, e = True, e[: -len("| not")].strip()
    m = re.fullmatch(r"(\w+)\s*(?:\|\s*(eq|ne|gt|lt)\((.*)\))?", e)
    if not m:
        raise SystemExit(f"cannot evaluate {expr!r}")
    port, op, arg = m.groups()
    v = ports.get(P(port))
    if op is None:
        r = bool(v)
    else:
        a = arg.strip()
        w = a[1:-1] if a[:1] in "'\"" else float(a)
        if isinstance(w, float) and not isinstance(v, (int, float)):
            v = 0.0 if v is None else v
        if isinstance(w, str) and v is None:
            v = ""
        r = {"eq": v == w, "ne": v != w, "gt": v > w, "lt": v < w}[op]
    return r != neg


def marks_shown(ports: dict) -> list[str]:
    global MARKS
    MARKS = MARKS or board_marks()
    return [mid for mid, exprs in MARKS if all(holds(x, ports) for x in exprs)]


def check_wait(at, label: str, clicks: list[int], lo: int, hi: int) -> list[str]:
    """One text step between two clicks (and before the first), none after the last; the ▶ (st_wait, exactly one
    mark on the board) just before each click; a title card or a step without text goes on by itself."""
    bad = []
    texts = [t for t, k, _ in ui_events(at, lo, hi) if k == "text"]
    edges = [lo] + clicks + [hi]
    per = [len([t for t in texts if edges[i] <= t < edges[i + 1]]) for i in range(len(edges) - 1)]
    if per != [1] * len(clicks) + [0]:
        i = next((j for j, x in enumerate(per) if x != (1 if j < len(clicks) else 0)), 0)
        bad.append(f"{label}: text steps between the clicks {per[max(0, i - 2):i + 3]} at click {i + 1} of "
                   f"{len(clicks)} (want one before each click)")
    for c in clicks:
        p = at.ports(c - 1)
        if p.get(P("st_wait")) is not True:
            bad.append(f"{label}: no advance mark at tick {c - 1}")
        elif len(marks_shown(p)) != 1:
            bad.append(f"{label}: advance marks {marks_shown(p)} at tick {c - 1} (want one)")
        COUNT["clicks"] += 1
    return bad


# ------------------------------------------------------------------------------------------------ the first tick

def first_tick(at, after: int, label: str) -> list[str]:
    t = D1.first_shown(at.tr, after, UI)
    if t is None:
        return [f"{label}: {UI} never shown after {after}"]
    bad = []
    empty = {"seg_topic": "", "thesis_label": "", "note_text": "", "note_done1": "", "note_done2": "",
             "note_on": False, "warn_text": "",
             "warn_kind": 0.0, "res_on": False, "res_title": "", "res_grade": "", "res_rounds": "", "res_s1": "",
             "res_s2": "", "ent_choose": False, "speech": "", "sys_line": "", "hint": "",
             "hint2": "", "tell_on": False, "ronpa_ready": False, "float_opp": "", "float_me": "",
             "ev_table": [], "ev_bag": [], "claims": [], "ochain": [], "pchain": [], "record": []}
    for k, v in empty.items():
        got = at.get(t, P(k))
        if got is None and v in ("", [], 0.0, False):
            got = v if k not in ("ev_table", "ev_bag", "claims", "ochain", "pchain", "record") else got
        if got != v:
            bad.append(f"{label}: first visible tick {t}: {k} = {got!r} (want {v!r})")
    return bad


# ------------------------------------------------------------------------------------------------ one recording

def check_run(label: str, rec: str, game: str, ticks: int, marks: dict, entry: str, picks: list, rounds: list,
              lang: str, seed: int, first: bool = True, views: dict | None = None) -> list[str]:
    at, err = run(rec, game, ticks, lang)
    bad = [f"{label}: stderr: {x}" for x in err.splitlines() if x.startswith(("warning:", "error:"))]
    memo = LN.Memo(claim_scenes=G.CLAIM_SCENES)
    s0 = G.initial_state(RA.ROUTES["1"].loadout if not rounds else rounds[0][0].loadout, CH, entry)
    opening, res = LN.staged_opening(CH, picks, debate_start_events(s0), memo)
    if res != entry:
        bad.append(f"{label}: the picks end {res}")
    lo = marks["begin"]
    hi = marks["lock1"] if rounds else marks["end"]
    bad += check_steps(at, f"{label} opening", lang, opening, lo, hi)
    # the topic line from stage 1's opening scene on (method_open; the engine's values are there since d1sStart)
    shown_open = [st for st in opening if G.shown(st)]
    tx = [t for t, k, _ in ui_events(at, lo, hi) if k == "text"]
    j = next((i for i, st in enumerate(shown_open) if st.scene == "method_open"), None)
    if j is not None and j < len(tx) and rounds:
        want_t = header(lang, rounds[0][0])["seg_topic"]
        if at.get(tx[j] + 2, P("seg_topic")) != want_t:
            bad.append(f"{label}: at stage 1's opening seg_topic = {at.get(tx[j] + 2, P('seg_topic'))!r} "
                       f"(want {want_t!r})")
    bad += no_stage_words(at, label, lo, marks["back"])
    bad += check_wait(at, f"{label} opening", marks.get("adv0", []), lo, hi)
    if first:
        bad += first_tick(at, lo, label)
    for t in marks.get("picks", []):      # the cards: no ▶, no step while they are offered
        p = at.ports(t - 1)
        if p.get(P("ent_choose")) is not True or p.get(P("st_wait")) or marks_shown(p):
            bad.append(f"{label}: at the pick t={t}: ent_choose {p.get(P('ent_choose'))}, st_wait "
                       f"{p.get(P('st_wait'))}, marks {marks_shown(p)}")
    if "stray" in marks:
        t = marks["stray"]
        if any(lo2 for lo2, k, _ in ui_events(at, t, t + 50)) or at.get(t + 30, P("ent_choose")) is not True:
            bad.append(f"{label}: the advance input at t={t} changed the entry's cards")
    tells = D1.tells_for(rounds, seed) if rounds else []
    end = marks["end"]
    for n, ((s, pa, oa), tl) in enumerate(zip(rounds, tells), start=1):
        s2, ev = resolve_round(s, pa, oa)
        hint = LN.tell_lines(s, tl, memo, LN.staged_keys())
        want = LN.round_steps(s, pa, oa, ev, s2, memo)
        if n < len(rounds):     # the host's line before the next round when it is its stage's last (stage_last_round)
            press = LN.press_steps(rounds[n][0], memo)
            want = want + press
            COUNT["press"] += bool(press)
        rl, rh = marks[f"lock{n}"], marks.get(f"lock{n + 1}", end)
        bad += check_steps(at, f"{label} R{n}", lang, want, rl, rh)
        bad += check_wait(at, f"{label} R{n}", marks.get(f"adv{n}", []), rl, rh)
        got_t = [(at.get(marks[f"chosen{n}"], P(w)), at.get(marks[f"chosen{n}"], P(k)))
                 for w, k in (("hint_who", "hint"), ("hint2_who", "hint2"))]
        got_t = [x for x in got_t if x[1]]
        if got_t != [(S[lang][w], S[lang][sk(k)]) for w, k in hint]:
            bad.append(f"{label} R{n}: tell lines {got_t} (want {hint}; no advice before the ask button)")
        if f"advice{n}" in marks:      # Arthur's advice after the button, in his slot of the box
            ta = marks[f"advice{n}"]
            slot = advice_slots(hint)
            wl = [(S[lang][w], S[lang][sk(k)]) for w, k in hint]
            while len(wl) < slot:
                wl.append(("", ""))
            wl[slot - 1] = (S[lang]["SPK_ARTHUR"], advice_text(lang, s))
            got_a = [(at.get(ta, P(w)) or "", at.get(ta, P(k)) or "") for w, k in (("hint_who", "hint"),
                                                                                   ("hint2_who", "hint2"))][:len(wl)]
            if got_a != wl:
                bad.append(f"{label} R{n}: after 問亞瑟的意見 {got_a} (want {wl})")
            COUNT["ask"] += 1
            COUNT["askReady"] += LN.break_ready(s)     # asked while the break-ready banner is up (BREAK_READY)
        want_f, got_f = floats_want(s, ev), floats_shown(at, rl, rh)
        if got_f != want_f:      # whole numbers, as the system lines (the preview: check_choosing)
            bad.append(f"{label} R{n}: floating numbers (his, hers) {got_f} (want {want_f})")
        COUNT["floats"] += len(want_f[0]) + len(want_f[1])
        want_cuts = D1.ref_cutins(s, ev)
        if D1.shown_cutins(_Tr(at.tr, UI), rl, rh, lang) != want_cuts:
            bad.append(f"{label} R{n}: cut-ins {D1.shown_cutins(_Tr(at.tr, UI), rl, rh, lang)} (want {want_cuts})")
        bad += check_choosing(at, label, lang, s, pa, n, marks, views)
        if n == G.WAIT_ROUND and label.startswith("route1") and lang == "zh-TW":
            t0 = marks[f"lock{n}"] + 60
            a, b = at.ports(t0), at.ports(t0 + 15 * 60)
            if (a.get(P("speech")), a.get(P("sys_line"))) != (b.get(P("speech")), b.get(P("sys_line"))) or \
                    not a.get(P("st_wait")):
                bad.append(f"{label} R{n}: the text changed (or did not wait) without input over 15 s")
        COUNT["rounds"] += 1
    final = resolve_round(*rounds[-1])[0] if rounds else None
    if final is not None and final.outcome:
        outro = LN.staged_outro(final.outcome, memo)
        bad += check_steps(at, f"{label} outro", lang, outro, end, marks["result"])
        bad += check_wait(at, f"{label} outro", marks.get("outro", []), end, marks["result"])
        t = marks["result"]
        rw = {"res_on": True, "res_title": S[lang]["UI_V2_SEG_RES_WIN" if final.outcome == "win" else "UI_V2_SEG_RES_LOSE"],
              "res_rounds": fill(lang, "UI_V2_RESULT_ROUNDS", n=len(rounds)),
              "phase": 2.0}
        g = S[lang]["UI_V2_GRADE_LABEL"], S[lang][f"UI_V2_GRADE_{final.grade}"]
        rw["res_grade"] = f"{g[0]}: {g[1]}" if lang == "en" else f"{g[0]}\u3000{g[1]}"
        for i in range(1, A.n + 1):        # one row per topic, as the notebook says it (16.14)
            rw[f"res_s{i}"] = done_line(lang, final, i)
        for k, v in rw.items():
            if at.get(t, P(k)) != v:
                bad.append(f"{label}: result {k} = {at.get(t, P(k))!r} (want {v!r})")
        tb = marks["back"]
        vis = at.vis(tb + 5)
        if "title" not in vis or UI in vis:
            bad.append(f"{label}: 回到標題: visible {sorted(vis)}")
    return bad


def no_stage_words(at, label: str, lo: int, hi: int) -> list[str]:
    """16.14: no removed stage port is written, no title card shows, and no string port of the screen (or of the cut-in
    layer) says a stage's number or name, from the debate's first tick to the result's button."""
    bad, seen = [], set()
    for t, p, v, c in at.tr.ticks:
        if not lo <= t < hi:
            continue
        for k in c:
            if k.startswith(f"{UI}.") and k[len(UI) + 1:] in REMOVED_PORTS:
                bad.append(f"{label}: t={t}: removed port {k} written")
            if k == "cutin.card_seq":
                bad.append(f"{label}: t={t}: a title card (cutin.card_seq)")
            val = p.get(k)
            if isinstance(val, str) and (k.startswith((f"{UI}.", "cutin.")) and STAGE_WORDS.search(val)
                                         and (k, val) not in seen):
                seen.add((k, val))
                bad.append(f"{label}: t={t}: {k} says {STAGE_WORDS.search(val).group(0)!r}: {val!r}")
    return bad


def board_ports_ok() -> list[str]:
    """The imported d1sdebate UI declares none of the removed stage ports and no stage words in its own text."""
    src = (ROOT / "ui" / "project" / UI / f"{UI}.xt").read_text(encoding="utf-8")
    bad = [f"board: the removed port {x} is still declared" for x in REMOVED_PORTS if re.search(rf"\b{x}\b", src)]
    return bad


def reachable() -> set:
    """The scenes the oracle reaches in its own coverage test (ref/tests/test_v2_drama_lines.py all_debates: the eight
    routes, the forced key-cut debate, three players x six carry sets x 20 seeds)."""
    import drama_sim as DSIM
    from sherefox_ref.v2 import routes_acts_lines as RL
    out: set = set()

    def add(d):
        for part in [d["opening"]] + [rd["press"] + rd["steps"] for rd in d["rounds"]]:
            out.update(x.scene for x in part if x.kind == "scene")
    for n in RA.ROUTES:
        add(RL.route_debate(n)[2])
    for player in ("bot", "random", "seeker"):
        for carry in DSIM.CARRY:
            for seed in range(20):
                add(DSIM.run(carry, seed, player)[0])
    return out


def coverage() -> list[str]:
    from sherefox_ref.v2 import drama as D
    every = [r.scene for r in D.load().index]
    reach = reachable()
    missing = [sc for sc in every if sc in reach and sc not in PLAYED]
    print(f"coverage: scenes {len(every)}, reachable per oracle {len([s for s in every if s in reach])}, played by "
          f"the game check {len([s for s in every if s in PLAYED])}" + (f", not played: {missing}" if missing else ""))
    return [f"coverage: scene {sc} (the oracle reaches it) is played by no checked recording" for sc in missing]


class _Tr:
    """check_d1_play.shown_cutins reads cutin.* only; it needs the trace's ticks."""

    def __init__(self, tr, ui):
        self.ticks = tr.ticks


def main() -> int:
    args = sys.argv[1:]
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    tw = TempWatch().__enter__()   # tests/tempwatch.py: only what this run creates counts as a leak
    bad: list[str] = []
    try:
        if "--no-gen" not in args:
            subprocess.run([sys.executable, str(TESTS / "gen_d1s_play.py")], check=True, cwd=ROOT)
        compile_game()
        ticks = json.loads((TESTS / "d1s_ticks.json").read_text(encoding="utf-8"))
        for route in G.ROUTES:
            if only and route not in only:
                continue
            name = f"d1s_route{route}"
            for lang in (("zh-TW", "en") if route in ("1", "5") else ("zh-TW",)):
                b = check_run(f"route{route}[{lang}]", name, f"tests/d1splay_harness{route}", ticks[name],
                              ticks[name + "_marks"], G.entry_of(route), ticks[name + "_entry"], G.forced(route), lang,
                              CV.ui_debate_seed(1), views=G.priv_views(route))
                print(f"{'PASS' if not b else 'FAIL'} route {route} [{lang}] entry {G.entry_of(route)} "
                      f"({len(ticks[name + '_entry'])} picks), {len(G.forced(route))} rounds"
                      + (f" ({' '.join(map(str, G.COVER[route]))})" if route in G.COVER else ""))
                bad += b
        if not only:
            rounds = G.bot_rounds()
            b = check_run("bot[zh-TW]", "d1s_bot", ".", ticks["d1s_bot"], ticks["d1s_bot_marks"], "won",
                          ticks["d1s_bot_entry"], rounds, "zh-TW", G.BOT_DEBATE_SEED)
            print(f"{'PASS' if not b else 'FAIL'} bot run (seed {G.BOT_SEED}, debate seed {G.BOT_DEBATE_SEED}), "
                  f"{len(rounds)} rounds")
            bad += b
            at, err = run("d1s_twice", "tests/d1splay_harness1", ticks["d1s_twice"], "zh-TW")
            b = [f"twice: stderr: {x}" for x in err.splitlines() if x.startswith(("warning:", "error:"))]
            b += first_tick(at, ticks["d1s_twice_marks"]["first_begin"], "twice (first)")
            b += first_tick(at, ticks["d1s_twice_marks"]["again_begin"], "twice (second)")
            print(f"{'PASS' if not b else 'FAIL'} a second debate in the same run starts clean")
            bad += b
            bad += coverage()
            if not COUNT["askReady"]:
                bad.append("coverage: no recording asks Arthur while the break-ready banner is up (UI_V2_SEG_BREAK_READY)")
            bad += board_ports_ok()
    finally:
        if "--keep" not in args:
            import shutil
            for route in G.ROUTES:
                shutil.rmtree(G.harness_dir(route), ignore_errors=True)
    tw.__exit__(None, None, None)
    if tw.leaks:
        bad.append("temp: left behind: " + ", ".join(tw.leaks))
    for x in bad:
        print("FAIL " + x)
    print(f"steps {COUNT['steps']} (scene rows {COUNT['rows']}), rounds {COUNT['rounds']}, press lines "
          f"{COUNT['press']}, system lines with whole numbers {COUNT['nums']}, warnings {COUNT['warn']} + bag probes "
          f"{COUNT['warnB']}, previews {COUNT['pv']}, advice {COUNT['ask']} (with the break-ready banner "
          f"{COUNT['askReady']}), floating numbers {COUNT['floats']}, private views {COUNT['pview']}, clicks "
          f"{COUNT['clicks']}")
    print("ok" if not bad else f"FAILED: {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
