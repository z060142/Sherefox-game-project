"""The drama of the staged debate (00_core_rules.md §16.9, v2/22_debate_drama.md; data ref/data/d01s_drama/).

Which scene plays, when, and with which rows. Pure and table-driven, so a generated flow can reproduce it:

* ``load()`` parses the copied design tables (scene_index.csv, scene_line_conditions.csv, scene_line_swaps.csv, the
  scene files, scenes_en.csv, acts_strings.csv, ui_strings_d01.csv) into typed rows and **fails loudly**
  (``DramaDataError``) on anything outside the fixed vocabulary of 22_debate_drama.md 「播放條件用固定的詞」.
* ``parse_cond`` / ``Cond``: the condition grammar of ``requires`` and of the per-line conditions (below), with the
  condition also in disjunctive normal form (a list of AND-ed terms with fixed term codes) for the flow.
* ``DramaState``: the per-debate drama state, a fixed set of small integers (``to_map`` gives the flow's keys).
* ``play_event``: given the state and one event (with its ``Ctx``), the plays it starts: the prefix and the scene
  (rows resolved: line conditions, swaps, the ``{claim}`` fill), the ``next`` chain, ``line:`` continuations and the
  ``do:`` actions. It updates the state (played scenes, the one-scene-per-round counter).
* ``apply_event`` updates the state for an event before its scenes are chosen; ``note_line`` sets the excuse flags
  for a line that is played.

Grammar (``requires`` and the line conditions)::

    expr   := and ('|' and)*          # '|' or
    and    := unary ('&' unary)*      # '&' and (binds tighter than '|')
    unary  := '!' unary | '(' expr ')' | term       # '!' negates what follows, a whole comparison included
    term   := entry_won | stage_won | stage_claim_broken | noted_claim | note_pending | topic_closed
            | opp_off_guard | flag_set_this_round
            | flag:<excuse flag> | played:<scene in the index>
            | reason=<int> | stages_won<op><int> | opp_hp<op><int>% | player_pct<op>opp_pct
    op     := '>=' | '<=' | '>' | '<' | '='

An empty condition is true. ``reason=<n>``: the reason the host is asking (in the design's word list since 9d3db8f).
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

REF_DIR = Path(__file__).resolve().parents[3]
DRAMA_DIR = REF_DIR / "data" / "d01s_drama"
DEBATE_JSON = REF_DIR / "data" / "d01s_debate.json"
PKG_JSON = REF_DIR.parent / "source" / "localization" / "d01" / "strings_d01.json"
SCRIPT_CSV = REF_DIR.parent / "source" / "localization" / "d01" / "script_d01.csv"


class DramaDataError(ValueError):
    """The drama tables hold something outside the fixed vocabulary, or point at something missing."""


# ------------------------------------------------------------------------------------------------ vocabulary

# event codes (the flow's numbers; 22_debate_drama.md 「播放條件用固定的詞」, design 9d3db8f)
# Round-start events (no ref event: the playback starts them from the state when a round begins, before the player
# chooses; lines.round_start_event / press_steps): stage_last_round (design 0bbc7af, 16.14) the last round of a stage
# that is not the final; rounds_left_4 / rounds_left_1 (design ca69901) the round with 4 / 1 rounds left of the
# debate's limit, that round included
EVENTS = ("entry_start", "entry_reason", "entry_correct", "entry_wrong", "entry_end", "stage_open", "stage_end",
          "claim_land", "claim_cut", "claim_dismantle", "claim_noted", "claim_refused", "round_limit",
          "stage_last_round", "rounds_left_4", "rounds_left_1")
ROUND_START_EVENTS = ("stage_last_round", "rounds_left_4", "rounds_left_1")
EVENT_CODE = {e: i + 1 for i, e in enumerate(EVENTS)}
CLAIM_EVENTS = ("claim_land", "claim_cut", "claim_dismantle")
KINDS = ("scene", "prefix")
NEXT_KINDS = ("scene", "line", "do")
DO_ACTIONS = ("land_noted_claim", "break")
STAGE_WORDS = ("entry", "final", "any")      # plus the issue names of acts.order (法, 機, 動)
ENTRY_STAGE, ANY_STAGE = 0, -1

SH, CE, AR = "SPK_SHEREFOX", "SPK_D01_CEDRIC", "SPK_ARTHUR"
SPEAKERS = {
    "Sherefox": SH, "塞德里克": CE, "亞瑟": AR, "巴斯克維爾": "SPK_INSPECTOR_BASKERVILLE",
    "海德太太": "SPK_MRS_HYDE", "布里格斯": "SPK_BRIGGS", "瑪莎": "SPK_MARTHA", "艾琳": "SPK_IRENE",
    "旁白": "", "": "",     # narration: no name plate
}
LEFT = ("Sherefox",)
CENTER = ("", "亞瑟", "巴斯克維爾", "布里格斯", "海德太太", "瑪莎", "艾琳")
RIGHT = ("塞德里克",)
FACES = ("鎮定", "不安", "動怒", "被逼到角落")
LIGHTS = ("", "cold", "spot_c", "spot_r")
# "card" (a title card) is in the designers' word list but no staged scene may use it since 16.14 (stages are not
# announced to the player; design 0bbc7af removed the three cards): the loader rejects it (build)
FXS = ("", "card", "flash", "shake", "speed", "zoom_r")

SCENE_HEADER = ["scene", "condition", "line", "speaker", "zh-TW", "existing_id", "left", "center", "right",
                "cedric_face", "light", "fx", "line_condition"]
INDEX_HEADER = ["scene", "kind", "file", "stage", "event", "claims", "card", "requires", "next", "once"]
COND_HEADER = ["scene", "line", "requires"]
SWAP_HEADER = ["scene", "line", "claim", "text_id"]
EN_HEADER = ["scene", "line", "speaker", "zh-TW", "en"]
STR_HEADER = ["ID", "zh-TW", "en"]

# term codes (the flow's numbers) and comparison codes
T_ENTRY_WON, T_REASON, T_STAGE_WON, T_STAGE_CLAIM_BROKEN, T_NOTED_CLAIM, T_NOTE_PENDING, T_TOPIC_CLOSED, \
    T_STAGES_WON, T_OPP_HP, T_OPP_OFF_GUARD, T_PCT, T_FLAG, T_FLAG_SET_THIS_ROUND, T_PLAYED = range(1, 15)
TERM_NAMES = {T_ENTRY_WON: "entry_won", T_REASON: "reason", T_STAGE_WON: "stage_won",
              T_STAGE_CLAIM_BROKEN: "stage_claim_broken", T_NOTED_CLAIM: "noted_claim",
              T_NOTE_PENDING: "note_pending", T_TOPIC_CLOSED: "topic_closed", T_STAGES_WON: "stages_won",
              T_OPP_HP: "opp_hp", T_OPP_OFF_GUARD: "opp_off_guard", T_PCT: "player_pct?opp_pct",
              T_FLAG: "flag", T_FLAG_SET_THIS_ROUND: "flag_set_this_round", T_PLAYED: "played"}
BOOL_TERMS = {"entry_won": T_ENTRY_WON, "stage_won": T_STAGE_WON, "stage_claim_broken": T_STAGE_CLAIM_BROKEN,
              "noted_claim": T_NOTED_CLAIM, "note_pending": T_NOTE_PENDING, "topic_closed": T_TOPIC_CLOSED,
              "opp_off_guard": T_OPP_OFF_GUARD, "flag_set_this_round": T_FLAG_SET_THIS_ROUND}
NUM_TERMS = {"reason": T_REASON, "stages_won": T_STAGES_WON, "opp_hp": T_OPP_HP}
OPS = (">=", "<=", ">", "<", "=")
OP_NONE, OP_EQ, OP_GE, OP_LE, OP_GT, OP_LT = range(6)
OP_CODE = {"=": OP_EQ, ">=": OP_GE, "<=": OP_LE, ">": OP_GT, "<": OP_LT}
OP_TEXT = {v: k for k, v in OP_CODE.items()}


@dataclass(frozen=True)
class Flag:
    """An excuse flag (debate_data_acts.json drama.excuse_flags) with its set_when made exact: the flag is set when
    one of `lines` is played (a scene row's existing_id after swaps counts) or one of `scenes` has played. Never set
    in a noted / refused round (§16.9). read_by is in the scene index (flag:<name> terms)."""

    name: str
    lines: tuple = ()
    scenes: tuple = ()


# drama.excuse_flags, set_when (design 9d3db8f):
#   excuse_candle: "L1' (CARD_D01_L1_RETRACT) spoken", "act1_win_cut played", "CUT_D01_03A_L1 played (03A or 12A cuts
#     L1)". CARD_D01_L1_RETRACT is also the line of his 周旋 re-raising L1 (the same excuse in his mouth); L1' said
#     with 強辯 (CARD_D01_L1R_PUSH, design 9d3db8f) is L1' spoken too (SPEC-QUESTION D8b).
#   excuse_only_uncle: "CARD_D01_L2_DOWN played".
#   excuse_unknown_codicil: "always: the last line of act1_win_cut, act1_win_links and act1_lose" (never read).
FLAGS = (
    Flag("excuse_candle", ("CARD_D01_L1_RETRACT", "CARD_D01_L1R_PUSH", "CUT_D01_03A_L1"), ("act1_win_cut",)),
    Flag("excuse_only_uncle", ("CARD_D01_L2_DOWN",), ()),
    Flag("excuse_unknown_codicil", (), ("act1_win_cut", "act1_win_links", "act1_lose")),
)
FLAG_INDEX = {f.name: i for i, f in enumerate(FLAGS)}

# The default lines a claim scene replaces (besides the exchange's own spoken lines, lines.py EXCHANGE, and every
# line that is a row's existing_id): a beat the scene rewrites with a new line. any_07 row 3 is Martha speaking up
# where BEAT_D01_07A_1 had her gasp (22_debate_drama.md 3: 瑪莎 opens up at 07A/07B).
EXTRA_REPLACED = {"any_07": ("BEAT_D01_07A_1",)}
# The default line a scene replaces by its event: the time-up line (the scene has the host call time; L016 stays,
# ch 0.3 "L005～L019 照舊": SPEC-QUESTION D9).
EVENT_REPLACED = {"round_limit": ("UI_V2_TIME_UP",)}


# ------------------------------------------------------------------------------------------------ conditions


@dataclass(frozen=True)
class Term:
    code: int
    op: int = OP_NONE
    arg: int = 0          # number (reason, stages_won, opp_hp percent) / flag index / index row number / -1 any flag
    text: str = ""

    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True)
class Cond:
    text: str
    ast: tuple           # ("true",) | ("term", Term) | ("not", x) | ("and", (..)) | ("or", (..))
    dnf: tuple           # ((Term, negated), ...) clauses OR-ed; one empty clause = true

    @property
    def empty(self) -> bool:
        return self.ast == ("true",)


TRUE = Cond("", ("true",), ((),))


def _tokens(text: str) -> list[str]:
    out, cur = [], ""
    for ch in text:
        if ch in "&|()!":
            if cur:
                out.append(cur)
                cur = ""
            out.append(ch)
        elif ch.isspace():
            raise DramaDataError(f"whitespace in condition {text!r}")
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def _term(tok: str, scenes: dict, where: str) -> Term:
    if tok in BOOL_TERMS:
        return Term(BOOL_TERMS[tok], text=tok)
    if tok.startswith("flag:"):
        name = tok[5:]
        if name not in FLAG_INDEX:
            raise DramaDataError(f"{where}: unknown excuse flag {name!r}")
        return Term(T_FLAG, arg=FLAG_INDEX[name], text=tok)
    if tok.startswith("played:"):
        name = tok[7:]
        if name not in scenes:
            raise DramaDataError(f"{where}: played:{name} names no scene of the index")
        return Term(T_PLAYED, arg=scenes[name], text=tok)
    for op in OPS:
        if op in tok:
            left, right = tok.split(op, 1)
            if any(o in right for o in "<>="):
                break
            if left == "player_pct" and right == "opp_pct":
                return Term(T_PCT, OP_CODE[op], 0, tok)
            if left in NUM_TERMS:
                pct = right.endswith("%")
                num = right[:-1] if pct else right
                if not num.isdigit() or pct != (left == "opp_hp"):
                    raise DramaDataError(f"{where}: bad value in {tok!r}")
                return Term(NUM_TERMS[left], OP_CODE[op], int(num), tok)
            break
    raise DramaDataError(f"{where}: unknown condition term {tok!r}")


def parse_cond(text: str, scenes: dict | None = None, where: str = "condition") -> Cond:
    """Parse a requires / line condition (grammar in the module docstring). `scenes` = scene name -> index row
    number (for played:)."""
    text = text.strip()
    if not text:
        return TRUE
    scenes = scenes or {}
    toks = _tokens(text)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take(t=None):
        nonlocal pos
        tok = peek()
        if tok is None or (t is not None and tok != t):
            raise DramaDataError(f"{where}: cannot parse {text!r}")
        pos += 1
        return tok

    def expr():
        parts = [conj()]
        while peek() == "|":
            take("|")
            parts.append(conj())
        return parts[0] if len(parts) == 1 else ("or", tuple(parts))

    def conj():
        parts = [unary()]
        while peek() == "&":
            take("&")
            parts.append(unary())
        return parts[0] if len(parts) == 1 else ("and", tuple(parts))

    def unary():
        tok = peek()
        if tok == "!":
            take("!")
            return ("not", unary())
        if tok == "(":
            take("(")
            x = expr()
            take(")")
            return x
        if tok is None or tok in "&|)":
            raise DramaDataError(f"{where}: cannot parse {text!r}")
        return ("term", _term(take(), scenes, where))

    ast = expr()
    if pos != len(toks):
        raise DramaDataError(f"{where}: trailing tokens in {text!r}")
    # flag_set_this_round refers to the flag the same condition names (one), else to any flag (-1) (SPEC-QUESTION D7)
    named = {t.arg for t in _terms(ast) if t.code == T_FLAG}
    fst = next(iter(named)) if len(named) == 1 else -1
    ast = _map_terms(ast, lambda t: replace(t, arg=fst) if t.code == T_FLAG_SET_THIS_ROUND else t)
    return Cond(text, ast, _dnf(ast))


def _terms(ast):
    if ast[0] == "term":
        yield ast[1]
    elif ast[0] == "not":
        yield from _terms(ast[1])
    elif ast[0] in ("and", "or"):
        for x in ast[1]:
            yield from _terms(x)


def _map_terms(ast, f):
    if ast[0] == "term":
        return ("term", f(ast[1]))
    if ast[0] == "not":
        return ("not", _map_terms(ast[1], f))
    if ast[0] in ("and", "or"):
        return (ast[0], tuple(_map_terms(x, f) for x in ast[1]))
    return ast


def _dnf(ast, neg: bool = False) -> tuple:
    """Disjunctive normal form: ((Term, negated), ...) clauses."""
    k = ast[0]
    if k == "true":
        return () if neg else ((),)
    if k == "term":
        return (((ast[1], neg),),)
    if k == "not":
        return _dnf(ast[1], not neg)
    is_and = (k == "and") != neg       # De Morgan
    parts = [_dnf(x, neg) for x in ast[1]]
    if not is_and:
        return tuple(c for p in parts for c in p)
    out = [()]
    for p in parts:
        out = [a + b for a in out for b in p]
    return tuple(out)


# ------------------------------------------------------------------------------------------------ tables


@dataclass(frozen=True)
class IndexRow:
    no: int              # position in scene_index.csv (0-based): the tie-break order and the played-flag number
    scene: str
    kind: str            # scene / prefix
    file: str
    stage: str           # as written
    stage_no: int        # 0 entry, 1..N stages, N + 1 final, -1 any
    events: tuple        # event names
    claims: tuple        # claim ids ('' = any)
    card: str            # card id ('' = any)
    requires: Cond
    next_kind: str       # '' / scene / line / do
    next_arg: str
    once: bool


@dataclass(frozen=True)
class SceneRow:
    scene: str
    line: int
    speaker: str         # as written (zh)
    who: str             # SPK_* key, '' = no name plate
    text: str            # zh-TW as written
    en: str              # scenes_en.csv ('' for a row with an existing_id)
    existing_id: str
    left: str
    center: str
    right: str
    face: str
    light: str
    fx: str
    note: str            # line_condition (for people)
    cond: Cond           # scene_line_conditions.csv
    swaps: tuple         # ((claim, text_id), ...) scene_line_swaps.csv

    @property
    def ident(self) -> str:
        return f"{self.scene}:{self.line}"

    @property
    def staging(self) -> tuple:
        return (self.left, self.center, self.right, self.face, self.light, self.fx)


@dataclass(frozen=True)
class Drama:
    index: tuple                      # IndexRow in file order
    by_name: dict                     # scene -> IndexRow
    rows: dict                        # scene -> (SceneRow, ...) in line order
    strings: dict                     # acts_strings.csv: id -> (zh, en)
    ui: dict                          # ui_strings_d01.csv: id -> (zh, en)
    unindexed: tuple                  # scenes in the scene files but not in the index (not debate scenes)
    keys: frozenset                   # every string id known (package + acts_strings + ui)
    claims: tuple                     # the chapter's claim ids in data order (note slot = index + 1)
    stage_of_word: dict               # stage word -> stage_no


def _read_csv(path: Path, header: list) -> list[dict]:
    raw = path.read_bytes().decode("utf-8")
    if raw.startswith("\ufeff"):
        raw = raw[1:]
    rd = csv.DictReader(io.StringIO(raw, newline=""))
    if rd.fieldnames != header:
        raise DramaDataError(f"{path.name}: header {rd.fieldnames} != {header}")
    return list(rd)


def _strings(path: Path) -> dict:
    out = {}
    raw = path.read_bytes().decode("utf-8").lstrip("\ufeff")
    for r in csv.DictReader(io.StringIO(raw, newline="")):
        out[r["ID"]] = (r["zh-TW"], r["en"])
    return out


def package_strings() -> dict:
    d = json.loads(PKG_JSON.read_text(encoding="utf-8"))
    return {k: (v["zh-TW"], v["en"]) for k, v in d.items()}


@lru_cache(maxsize=None)
def load(directory: str | None = None) -> Drama:
    from .data import load_chapter
    ch = load_chapter("d01s")
    return build(Path(directory) if directory else DRAMA_DIR, ch, frozenset(package_strings()))


CTX_TERMS = {T_STAGE_WON, T_STAGE_CLAIM_BROKEN, T_TOPIC_CLOSED, T_OPP_HP, T_OPP_OFF_GUARD, T_PCT}


def _ctx_terms(c: Cond) -> bool:
    """Whether a condition reads a value of the event's context (Ctx), not only the drama state."""
    return any(t.code in CTX_TERMS for cl in c.dnf for t, _ in cl)


def build(d: Path, ch, package_keys: frozenset) -> Drama:
    """Parse and validate the drama tables in directory `d` against chapter `ch` (staged) and the package keys."""
    a = ch.acts
    strings = _strings(d / "acts_strings.csv")
    ui = _strings(d / "ui_strings_d01.csv")
    keys = frozenset(package_keys) | frozenset(strings) | frozenset(ui)
    stage_of = {"entry": ENTRY_STAGE, "any": ANY_STAGE, "final": a.final}
    stage_of.update({iss: i + 1 for i, iss in enumerate(a.order)})
    idx_rows = _read_csv(d / "scene_index.csv", INDEX_HEADER)
    names = {}
    for i, r in enumerate(idx_rows):
        if r["scene"] in names or not r["scene"]:
            raise DramaDataError(f"scene_index.csv: scene {r['scene']!r} empty or listed twice")
        names[r["scene"]] = i
    index = []
    for i, r in enumerate(idx_rows):
        w = f"scene_index.csv {r['scene']}"
        if r["kind"] not in KINDS:
            raise DramaDataError(f"{w}: unknown kind {r['kind']!r}")
        if r["stage"] not in stage_of:
            raise DramaDataError(f"{w}: unknown stage {r['stage']!r}")
        evs = tuple(r["event"].split("|"))
        for e in evs:
            if e not in EVENTS:
                raise DramaDataError(f"{w}: unknown event {e!r}")
        claims = tuple(c for c in r["claims"].split("|") if c)
        for c in claims:
            if c not in ch.claims:
                raise DramaDataError(f"{w}: unknown claim {c!r}")
        if r["card"] and r["card"] not in ch.cards:
            raise DramaDataError(f"{w}: unknown card {r['card']!r}")
        nk, na = "", ""
        if r["next"]:
            if ":" not in r["next"]:
                raise DramaDataError(f"{w}: next {r['next']!r} has no prefix")
            nk, na = r["next"].split(":", 1)
            if nk not in NEXT_KINDS:
                raise DramaDataError(f"{w}: unknown next prefix {nk!r}")
            if nk == "scene" and na not in names:
                raise DramaDataError(f"{w}: next scene {na!r} is not in the index")
            if nk == "line" and na not in keys:
                raise DramaDataError(f"{w}: next line {na!r} is no string")
            if nk == "do" and na not in DO_ACTIONS:
                raise DramaDataError(f"{w}: unknown action do:{na}")
        if r["once"] not in ("0", "1"):
            raise DramaDataError(f"{w}: once {r['once']!r}")
        # a round-start event plays before the round is shown: its rows cannot ask the round's context
        # (lines.press_steps)
        if set(evs) & set(ROUND_START_EVENTS) and (len(evs) > 1 or r["kind"] != "scene"
                                                   or _ctx_terms(parse_cond(r["requires"], names, w))):
            raise DramaDataError(f"{w}: a round-start scene ({'/'.join(ROUND_START_EVENTS)}) is a scene of that event "
                                 f"alone, without context terms in requires")
        if r["kind"] == "prefix" and not set(evs) <= set(CLAIM_EVENTS):
            raise DramaDataError(f"{w}: a prefix goes before a claim's scene; event {r['event']!r}")
        index.append(IndexRow(i, r["scene"], r["kind"], r["file"], r["stage"], stage_of[r["stage"]], evs, claims,
                              r["card"], parse_cond(r["requires"], names, w), nk, na, r["once"] == "1"))
    # per-line conditions and swaps
    conds = {}
    for r in _read_csv(d / "scene_line_conditions.csv", COND_HEADER):
        key = (r["scene"], int(r["line"]))
        if r["scene"] not in names:
            raise DramaDataError(f"scene_line_conditions.csv: scene {r['scene']!r} is not in the index")
        if key in conds:
            raise DramaDataError(f"scene_line_conditions.csv: {key} twice")
        conds[key] = parse_cond(r["requires"], names, f"scene_line_conditions.csv {key}")
    swaps: dict = {}
    for r in _read_csv(d / "scene_line_swaps.csv", SWAP_HEADER):
        key = (r["scene"], int(r["line"]))
        if r["scene"] not in names:
            raise DramaDataError(f"scene_line_swaps.csv: scene {r['scene']!r} is not in the index")
        if r["claim"] not in ch.claims:
            raise DramaDataError(f"scene_line_swaps.csv {key}: unknown claim {r['claim']!r}")
        if r["text_id"] not in keys:
            raise DramaDataError(f"scene_line_swaps.csv {key}: {r['text_id']!r} is no string")
        swaps.setdefault(key, []).append((r["claim"], r["text_id"]))
    en = {}
    for r in _read_csv(d / "scenes_en.csv", EN_HEADER):
        en[(r["scene"], int(r["line"]))] = r["en"]
    # the scene files
    files = sorted({r.file for r in index} | {"bridge_scenes.csv"})
    rows: dict = {}
    file_of: dict = {}
    for f in files:
        p = d / f
        if not p.exists():
            raise DramaDataError(f"scene file {f} is missing")
        for r in _read_csv(p, SCENE_HEADER):
            sc = r["scene"]
            w = f"{f} {sc}:{r['line']}"
            if sc in file_of and file_of[sc] != f:
                raise DramaDataError(f"{w}: scene also in {file_of[sc]}")
            file_of[sc] = f
            n = int(r["line"])
            if r["speaker"] not in SPEAKERS:
                raise DramaDataError(f"{w}: unknown speaker {r['speaker']!r}")
            for col, ok in (("left", LEFT), ("center", CENTER), ("right", RIGHT), ("cedric_face", FACES),
                            ("light", LIGHTS), ("fx", FXS)):
                if r[col] not in ok:
                    raise DramaDataError(f"{w}: unknown {col} {r[col]!r}")
            if r["fx"] == "card":
                raise DramaDataError(f"{w}: a title card (fx card): stages are not announced to the player (16.14)")
            if r["existing_id"] and r["existing_id"] not in keys:
                raise DramaDataError(f"{w}: existing_id {r['existing_id']!r} is no string")
            e = en.get((sc, n), "")
            rows.setdefault(sc, []).append(SceneRow(
                sc, n, r["speaker"], SPEAKERS[r["speaker"]], r["zh-TW"], e, r["existing_id"], r["left"],
                r["center"], r["right"], r["cedric_face"], r["light"], r["fx"], r["line_condition"],
                conds.get((sc, n), TRUE), tuple(swaps.get((sc, n), ()))))
    # line numbers rise and start at 1 or later: a row the designers delete keeps the others' numbers (design
    # 0bbc7af: the title cards, line 1 of method_open / act1_open / final_open), so a scene may start at 2 or have a gap
    for sc, rs in rows.items():
        ns = [x.line for x in rs]
        if ns[0] < 1 or any(b <= a for a, b in zip(ns, ns[1:])):
            raise DramaDataError(f"{file_of[sc]} {sc}: line numbers {ns} do not rise from 1 or more")
    for r in index:
        if r.scene not in rows:
            raise DramaDataError(f"scene_index.csv {r.scene}: no rows in {r.file}")
        if file_of[r.scene] != r.file:
            raise DramaDataError(f"scene_index.csv {r.scene}: rows are in {file_of[r.scene]}, not {r.file}")
    for key in list(conds) + list(swaps):
        sc, n = key
        if not any(x.line == n for x in rows.get(sc, ())):
            raise DramaDataError(f"line condition / swap {key} points at a missing line")
    for r in index:
        if set(r.events) & set(ROUND_START_EVENTS) and any(_ctx_terms(conds[k]) for k in conds if k[0] == r.scene):
            raise DramaDataError(f"{r.scene}: a round-start scene's line condition reads the round's context")
    for (sc, n) in en:
        if not any(x.line == n for x in rows.get(sc, ())):
            raise DramaDataError(f"scenes_en.csv {sc}:{n} points at a missing line")
    for sc, rs in rows.items():
        for x in rs:
            if not x.existing_id and (sc, x.line) not in en:
                raise DramaDataError(f"scenes_en.csv: no English for the new line {sc}:{x.line}")
    # excuse flags: every flag of the chapter data's drama section has its exact set_when here
    data_flags = _data_flags()
    if data_flags is not None and set(data_flags) != set(FLAG_INDEX):
        raise DramaDataError(f"drama.excuse_flags {sorted(data_flags)} != the flag table {sorted(FLAG_INDEX)}")
    for cid in _retract_data():
        for part, k in retract_loc(cid, keys).items():
            if k and k not in keys:
                raise DramaDataError(f"retraction card {cid}: {part} string {k!r} is missing")
    for f in FLAGS:
        for k in f.lines:
            if k not in keys:
                raise DramaDataError(f"flag {f.name}: {k} is no string")
        for sc in f.scenes:
            if sc not in names:
                raise DramaDataError(f"flag {f.name}: {sc} is not in the index")
    return Drama(tuple(index), {r.scene: r for r in index}, {k: tuple(v) for k, v in rows.items()}, strings, ui,
                 tuple(sc for sc in rows if sc not in names), keys, tuple(ch.claims), stage_of)


@lru_cache(maxsize=None)
def _retract_data() -> dict:
    """retraction card id -> its data `retract` entry (from the chapter data copy)."""
    try:
        d = json.loads(DEBATE_JSON.read_text(encoding="utf-8"))
    except OSError:
        return {}
    out = {}
    for c in d.get("opponent", {}).get("cards", ()):
        rt = c.get("retract")
        if rt:
            out[rt["id"]] = {"parent": c["id"], **rt}
    return out


def retract_loc(card: str, keys=None) -> dict:
    """The strings of a retraction card X' (§16.6): label, state (立論), push (強辯), down (knocked down). From the data's
    `retract.loc` (design 9d3db8f); without it (an older data copy), the same conventional keys CARD_D01_XR(_SHORT /
    _PUSH / _DOWN) when they are strings, else X's: its label, its 改口 line for both 立論 and 強辯, no down line."""
    rt = _retract_data().get(card, {})
    loc = rt.get("loc")
    if loc:
        return {k: loc.get(k, "") for k in ("label", "state", "push", "down")}
    parent = rt.get("parent", card.rstrip("'"))
    keys = load().keys if keys is None else keys
    conv = f"CARD_D01_{parent}R"
    state = f"CARD_D01_{parent}_RETRACT"
    return {"label": conv if conv in keys else f"CARD_D01_{parent}",
            "state": state,
            "push": f"{conv}_PUSH" if f"{conv}_PUSH" in keys else state,
            "down": f"{conv}_DOWN" if f"{conv}_DOWN" in keys else ""}


def _data_flags():
    """The flag names of drama.excuse_flags in the chapter data copy (None when that copy has no drama section)."""
    try:
        d = json.loads(DEBATE_JSON.read_text(encoding="utf-8"))
    except OSError:
        return None
    dr = d.get("drama") or {}
    fl = dr.get("excuse_flags")
    return None if fl is None else [f["flag"] for f in fl]


# ------------------------------------------------------------------------------------------------ state


@dataclass
class DramaState:
    """The per-debate drama state. Every field is a small integer (lists have a fixed length): see to_map."""

    n_scenes: int
    stage: int = ENTRY_STAGE         # 0 the entry exchange, 1..N stages, N + 1 final
    reason: int = 0                  # the entry reason being asked / answered (0 none)
    entry: int = 0                   # 0 pending, 1 won, 2 lost
    stages_won: int = 0
    note: int = 0                    # the pending noted claim: claim index + 1 (0 none)
    round: int = 0                   # the round being played (0 = the opening)
    held: int = 0                    # 1 while a noted / refused round plays (no excuse flag is set)
    scene_round: int = 0             # the last round in which a land / cut / dismantle scene played
    played: list = field(default_factory=list)   # per index row: 1 played this debate
    flags: list = field(default_factory=list)    # per flag: 0 unset, else the round it was set in

    def __post_init__(self):
        if not self.played:
            self.played = [0] * self.n_scenes
        if not self.flags:
            self.flags = [0] * len(FLAGS)

    def to_map(self, dr: Drama) -> dict:
        """The flow's numeric keys (docs/debate-drama-v2.md §2)."""
        m = {"dStg": self.stage, "dRsn": self.reason, "dEnt": self.entry, "dSw": self.stages_won,
             "dNote": self.note, "dRnd": self.round, "dHeld": self.held, "dScR": self.scene_round}
        for r in dr.index:
            m[f"dP{r.no}"] = self.played[r.no]
        for i, f in enumerate(FLAGS):
            m[f"dF{i}"] = self.flags[i]
        return m


def new_state(dr: Drama) -> DramaState:
    return DramaState(len(dr.index))


@dataclass(frozen=True)
class Ctx:
    """What one event brings besides the state: its fields and the engine values its conditions read."""

    event: str
    claim: str = ""                  # claim events, claim_noted / refused, the recall
    card: str = ""                   # claim_cut / claim_dismantle
    stage_won: bool = False          # stage_end
    thesis_broken: bool = False      # stage_end
    topic_closed: bool = False       # claim_refused: the claim's stage is already past
    opp_hp: float = 0.0              # his credibility at the start of the round (§16.7 (c))
    opp_max: float = 1.0
    off_guard: bool = False          # he is off guard at the start of the round
    player_pct: float = 0.0          # credibility percentages after the round's settlement (round_limit)
    opp_pct: float = 0.0


def _cmp(op: int, a: float, b: float) -> bool:
    return {OP_EQ: a == b, OP_GE: a >= b, OP_LE: a <= b, OP_GT: a > b, OP_LT: a < b}[op]


def eval_term(t: Term, ds: DramaState, ctx: Ctx, dr: Drama) -> bool:
    c = t.code
    if c == T_ENTRY_WON:
        return ds.entry == 1
    if c == T_REASON:
        return _cmp(t.op, ds.reason, t.arg)
    if c == T_STAGE_WON:
        return ctx.stage_won
    if c == T_STAGE_CLAIM_BROKEN:
        return ctx.thesis_broken
    if c == T_NOTED_CLAIM:
        return ds.note != 0 and _claim_stage(dr.claims[ds.note - 1]) == ds.stage
    if c == T_NOTE_PENDING:
        return ds.note != 0
    if c == T_TOPIC_CLOSED:
        return ctx.topic_closed
    if c == T_STAGES_WON:
        return _cmp(t.op, ds.stages_won, t.arg)
    if c == T_OPP_HP:
        return _cmp(t.op, ctx.opp_hp * 100, t.arg * ctx.opp_max)
    if c == T_OPP_OFF_GUARD:
        return ctx.off_guard
    if c == T_PCT:
        return _cmp(t.op, ctx.player_pct, ctx.opp_pct)
    if c == T_FLAG:
        return ds.flags[t.arg] > 0
    if c == T_FLAG_SET_THIS_ROUND:
        fl = range(len(FLAGS)) if t.arg < 0 else (t.arg,)
        return any(ds.flags[i] == ds.round and ds.round > 0 for i in fl)
    if c == T_PLAYED:
        return ds.played[t.arg] == 1
    raise AssertionError(t)


def holds(cond: Cond, ds: DramaState, ctx: Ctx, dr: Drama) -> bool:
    """Evaluate on the DNF (the flow's form); equal to the tree by construction (tested)."""
    return any(all(eval_term(t, ds, ctx, dr) != neg for t, neg in clause) for clause in cond.dnf)


def holds_tree(ast, ds, ctx, dr) -> bool:
    k = ast[0]
    if k == "true":
        return True
    if k == "term":
        return eval_term(ast[1], ds, ctx, dr)
    if k == "not":
        return not holds_tree(ast[1], ds, ctx, dr)
    if k == "and":
        return all(holds_tree(x, ds, ctx, dr) for x in ast[1])
    return any(holds_tree(x, ds, ctx, dr) for x in ast[1])


@lru_cache(maxsize=None)
def _chapter():
    from .data import load_chapter
    return load_chapter("d01s")


def _claim_stage(claim: str) -> int:
    from . import known as K
    return K.claim_stage(_chapter(), claim)


# ------------------------------------------------------------------------------------------------ selection


@dataclass(frozen=True)
class Row:
    """One resolved row of a scene as it plays."""

    scene: str
    line: int
    who: str
    key: str              # the string it shows: the existing id (after a swap), '' for a new line
    text: str             # zh-TW (the existing string's text when key is set)
    staging: tuple        # left, center, right, Cedric's face, light, fx
    args: tuple = ()      # (("claim", "CLM_D01_11A_SHORT"),) for {claim}

    @property
    def ident(self) -> str:
        return f"{self.scene}:{self.line}"


@dataclass(frozen=True)
class Play:
    """What an event starts: a scene's rows, a script line to continue with, a do: action, or (recall without a land
    scene) the recalled claim's own line."""

    kind: str             # scene / line / do / claim_line
    scene: str = ""
    rows: tuple = ()
    key: str = ""         # line: the string id; claim_line: the claim id; do: the action
    ok: bool = True       # do: whether the rules did it this round


def stage_matches(r: IndexRow, ds: DramaState) -> bool:
    return r.stage_no == ANY_STAGE or r.stage_no == ds.stage


def claim_level(r: IndexRow) -> bool:
    """A claim-level scene: a prefix, or a scene started only by claim_land / claim_cut / claim_dismantle."""
    return r.kind == "prefix" or set(r.events) <= set(CLAIM_EVENTS)


def candidates(dr: Drama, ds: DramaState, ctx: Ctx, claim_scenes: bool = True) -> list[IndexRow]:
    """Index rows that may play for the event, in index order (rule 1 of the selection). `claim_scenes` False:
    claim-level rows are left out, as if the index had none."""
    out = []
    for r in dr.index:
        if not claim_scenes and claim_level(r):
            continue
        if ctx.event not in r.events or not stage_matches(r, ds):
            continue
        if r.claims and ctx.claim not in r.claims:
            continue
        if r.card and ctx.card != r.card:
            continue
        if r.once and ds.played[r.no]:
            continue
        if not holds(r.requires, ds, ctx, dr):
            continue
        out.append(r)
    return out


def rows_of(dr: Drama, scene: str, ds: DramaState, ctx: Ctx, claim: str = "", skip_first: bool = False,
            strings: dict | None = None) -> tuple:
    """A scene's rows as they play: rows whose line condition fails are left out, a swap for `claim` replaces the
    row's string, {claim} is the recalled / noted claim's short label."""
    out = []
    for x in dr.rows[scene]:
        if skip_first and x is dr.rows[scene][0]:     # the scene's first row (its number may be above 1)
            continue
        if not holds(x.cond, ds, ctx, dr):
            continue
        key = x.existing_id
        for c, tid in x.swaps:
            if c == claim:
                key = tid
        text = x.text
        if key and strings is not None and key in strings:
            text = strings[key]
        args = ()
        if "{claim}" in x.text:
            args = (("claim", f"CLM_D01_{claim}_SHORT"),)
        out.append(Row(scene, x.line, x.who, key, text, x.staging, args))
    return tuple(out)


def _mark(ds: DramaState, r: IndexRow, ctx: Ctx) -> None:
    ds.played[r.no] = 1
    if r.kind == "scene" and ctx.event in CLAIM_EVENTS:
        ds.scene_round = ds.round


def play_event(dr: Drama, ds: DramaState, ctx: Ctx, recalled: str = "", broke: bool = False,
               strings: dict | None = None, claim_scenes: bool = True) -> list[Play]:
    """The plays one event starts (selection rules in docs/debate-drama-v2.md §4). `recalled` = the claim the
    round's recall_land lands (for do:land_noted_claim), `broke` = the round has a keystone_break (do:break)."""
    out: list[Play] = []
    cands = candidates(dr, ds, ctx, claim_scenes)
    # a scene that is the `next` of another candidate plays after it, never in its place (22_debate_drama.md at
    # 9d3db8f: "被別人的 next 指到的場景不參加上一條的比較": opening -> recall -> the claim's land version)
    targets = {r.next_arg for r in cands if r.next_kind == "scene"}
    cands = [r for r in cands if r.scene not in targets]
    pre = next((r for r in cands if r.kind == "prefix"), None)
    sc = next((r for r in cands if r.kind == "scene"), None)
    if sc is not None and ctx.event in CLAIM_EVENTS and ds.scene_round == ds.round and ds.round > 0:
        sc = None                       # at most one land / cut scene per round
    if pre is not None:
        out.append(Play("scene", pre.scene, rows_of(dr, pre.scene, ds, ctx, ctx.claim, strings=strings)))
        _mark(ds, pre, ctx)
    if sc is not None:
        _chain(dr, ds, ctx, sc, out, recalled, broke, strings, set(), claim_scenes)
    return out


def _chain(dr, ds, ctx, r: IndexRow, out, recalled, broke, strings, seen, claim_scenes=True) -> None:
    if r.scene in seen:
        raise DramaDataError(f"next chain loops at {r.scene}")
    seen.add(r.scene)
    claim = ctx.claim or (dr.claims[ds.note - 1] if ds.note else "")   # recall: {claim} is the noted claim
    out.append(Play("scene", r.scene, rows_of(dr, r.scene, ds, ctx, claim, strings=strings)))
    _mark(ds, r, ctx)
    if r.next_kind == "scene":
        # SPEC-QUESTION D2: a chained scene plays only if its stage, once and requires hold now; the entry and
        # stage-change chains are skipped that way and their scenes come with their own events
        t = dr.by_name[r.next_arg]
        if (stage_matches(t, ds) and not (t.once and ds.played[t.no]) and holds(t.requires, ds, ctx, dr)
                and (claim_scenes or not claim_level(t))):
            _chain(dr, ds, ctx, t, out, recalled, broke, strings, seen, claim_scenes)
    elif r.next_kind == "line":
        out.append(Play("line", key=r.next_arg))
    elif r.next_kind == "do" and r.next_arg == "break":
        out.append(Play("do", key="break", ok=broke))  # SPEC-QUESTION D4: the rules break; the scene does not
    elif r.next_kind == "do" and r.next_arg == "land_noted_claim":
        if recalled:
            out += land_noted(dr, ds, ctx, recalled, strings, claim_scenes)


def land_scene(dr: Drama, ds: DramaState, ctx: Ctx, claim: str, claim_scenes: bool = True) -> IndexRow | None:
    """The land version of `claim`'s scene that may play now (stage, once, requires), first in index order."""
    c2 = replace(ctx, event="claim_land", claim=claim, card="")
    return next((r for r in candidates(dr, ds, c2, claim_scenes) if r.kind == "scene"), None)


def land_noted(dr: Drama, ds: DramaState, ctx: Ctx, claim: str, strings: dict | None = None,
               claim_scenes: bool = True) -> list[Play]:
    """do:land_noted_claim (22_debate_drama.md): the claim's land scene from its second row (the claim's line was
    said when it was noted), else the claim's own line."""
    r = land_scene(dr, ds, ctx, claim, claim_scenes)
    if r is None:
        return [Play("claim_line", key=claim)]
    c2 = replace(ctx, event="claim_land", claim=claim, card="")
    rows = rows_of(dr, r.scene, ds, c2, claim, skip_first=True, strings=strings)
    ds.played[r.no] = 1   # not the round's land / cut scene; no prefix at a recall (SPEC-QUESTION D6)
    return [Play("scene", r.scene, rows)]


# ------------------------------------------------------------------------------------------------ state updates


def apply_event(dr: Drama, ds: DramaState, ev: dict) -> None:
    """Update the state for an event (before its scenes are chosen). `ev` is a reference-model event dict."""
    k = ev["kind"]
    if k == "entry_reason":
        ds.reason = ev["reason"]
    elif k in ("entry_correct", "entry_wrong"):
        ds.reason = ev["reason"]
    elif k == "entry_end":
        ds.entry = 1 if ev["won"] else 2
    elif k == "stage_open":
        ds.stage = ev["stage"]
    elif k == "stage_end":
        ds.stages_won = ev["stages_won"]
    elif k == "claim_noted":
        ds.note = dr.claims.index(ev["claim"]) + 1
    elif k == "recall_land":
        ds.note = 0


def note_line(ds: DramaState, key: str = "", scene: str = "") -> None:
    """A line was played (key) or a scene finished (scene): set the excuse flags it sets. Not in a noted / refused
    round, whoever speaks (SPEC-QUESTION D8)."""
    if ds.held or ds.round <= 0:
        return
    for i, f in enumerate(FLAGS):
        if ds.flags[i]:
            continue
        if (key and key in f.lines) or (scene and scene in f.scenes):
            ds.flags[i] = ds.round


def drama_event(ev: dict) -> str:
    """The drama event name of a reference-model event ('' when it starts no scene)."""
    k = ev["kind"]
    if k == "claim_blocked":
        return "claim_refused"
    return k if k in EVENTS else ""


# ------------------------------------------------------------------------------------------------ flow tables

NEXT_CODE = {"": 0, "scene": 1, "line": 2, "do": 3}
DO_CODE = {"land_noted_claim": 1, "break": 2}
KIND_CODE = {"scene": 1, "prefix": 2}


def dnf_text(cond: Cond) -> str:
    """The DNF as the doc writes it: clauses joined by ' OR ', terms by ' AND ', a negated term with 'NOT '."""
    if cond.empty:
        return "TRUE"
    return " OR ".join(" AND ".join(("NOT " if n else "") + t.text for t, n in cl) for cl in cond.dnf)


def flow_tables(dr: Drama | None = None) -> dict:
    """The tables a flow builds from the CSVs (docs/debate-drama-v2.md §3), as lists of dicts:

    * ``cond``: one row per term of a condition's DNF: cond (id, 0 = always true, no rows), clause (1..), code,
      op, arg, neg. A condition holds when some clause has all its rows true.
    * ``scene``: one row per index row, in index order: no, scene, kind, stage, events (bit mask: 1 << event code),
      claims ('|'), card, cond, next (0 none / 1 scene / 2 line / 3 do), next_scene (index no or -1), next_line,
      next_do (1 land_noted_claim / 2 break), once.
    * ``row``: one row per scene row of an indexed scene: scene, line, who, key (string id or ''), ident
      (scene:line), left, center, right, face, light, fx, cond, swap_claim / swap_key ('|'-joined, same order),
      claim_fill (1 when the text has {claim})."""
    dr = dr or load()
    conds: dict = {}
    crow: list = []

    def cid(c: Cond) -> int:
        if c.empty:
            return 0
        if c.text not in conds:
            conds[c.text] = len(conds) + 1
            for k, cl in enumerate(c.dnf, 1):
                for t, neg in cl:
                    crow.append({"cond": conds[c.text], "clause": k, "code": t.code, "op": t.op, "arg": t.arg,
                                 "neg": int(neg), "text": t.text})
        return conds[c.text]

    scenes = []
    for r in dr.index:
        scenes.append({
            "no": r.no, "scene": r.scene, "kind": KIND_CODE[r.kind], "stage": r.stage_no,
            "events": sum(1 << EVENT_CODE[e] for e in r.events), "claims": "|".join(r.claims), "card": r.card,
            "cond": cid(r.requires), "next": NEXT_CODE[r.next_kind],
            "next_scene": dr.by_name[r.next_arg].no if r.next_kind == "scene" else -1,
            "next_line": r.next_arg if r.next_kind == "line" else "",
            "next_do": DO_CODE.get(r.next_arg, 0) if r.next_kind == "do" else 0, "once": int(r.once)})
    rows = []
    for r in dr.index:
        for x in dr.rows[r.scene]:
            rows.append({
                "scene": r.no, "line": x.line, "who": x.who, "key": x.existing_id, "ident": x.ident,
                "left": x.left, "center": x.center, "right": x.right, "face": x.face, "light": x.light, "fx": x.fx,
                "cond": cid(x.cond), "swap_claim": "|".join(c for c, _ in x.swaps),
                "swap_key": "|".join(k for _, k in x.swaps), "claim_fill": int("{claim}" in x.text)})
    return {"cond": crow, "scene": scenes, "row": rows, "cond_text": {v: k for k, v in conds.items()}}
