"""What the D01 debate screen says, line by line (v2 demo 4.3; ch §2 S07, §9, §11, §12.0-§12.4).

This is the oracle of the debate UI's playback (tools/gen_debui_v2.py, docs/flows.md §4.12): a pure function of the
round's records (the engine's d1Events, which equal the ref events, debate-engine-v2 §2.3) and of the state, so the
UI and the tests read the same selection rule.

* ``tell_lines``: the lines shown with the tell, before the player chooses (v2 demo E5, design 6a94528 / 93d037b; ch
  §11 「亞瑟提示的時機」「其他台詞的時機」): on a clear tell his own tell line ``TELL_D01_<action>_n`` (the lines of
  that action in turn, per debate; never on a vague tell: it would tell his real action), then at most one hint of
  Arthur's, the first of this list whose condition holds and whose uses are not spent (a spent one falls through to
  the next): 1 ``HINT_LAST`` his last card's tell, the dying gasp included (every time); 2 ``HINT_SLIP`` a half
  sentence (every time); 3 ``HINT_KEY`` the tell box holds the keystone (once per debate); 4 ``HINT_NOCUT`` the tell
  box holds a lie and no claim in this round's picker that shows as 正論 is in its breakable list (sophistry does not
  count; once); 5 ``HINT_FACT`` the tell box holds a favourable fact (once); 6 the action hint
  ``HINT_ASSERT``/``PUSH``/``REBUT``/``STALL``, on a clear tell only (once per action). 3-5 read the tell box's card,
  clear or vague. In the endgame the P05 beat ``BEAT_D01_LASTCARD_1`` comes before Arthur's hint and the dying gasp's
  S07 L010 (his) after it (ch §12.1 R9, §12.3 R5). None in the §7.5 round.
* ``round_steps``: the playback of one round. Every record gives at most one main step (his or her spoken line and
  a system line shown together), with extra steps before (``pre``) or after (``post``) it for the S07 lines, the
  ``BEAT_D01_*`` interludes and the §9 / §11 lines that have a speaker of their own. After the last record, one tail
  step (破竹維持). Empty steps are dropped. E5 (plan E5's timing list): 破竹 up -> SHF_HACHIKU_n, the debate's first
  time ART_HACHIKU after it; his first 破防 of the debate -> SHF_SHAKEN (the broken record); he enters 困獸 ->
  ART_CORNERED; a sophistry link lands (not a psych card) -> SYS_D01_CRACK after the link's other lines; after the
  last record the tail steps in order: 破竹維持, the debate's first psych card SYS_D01_PSYCH_NOTE, a private matter
  said SYS_D01_PRIVATE (once per claim), cover set and not triggered SYS_D01_COVER_WASTED (a normal round the debate
  goes on after). The chapter shows the psych note (B R1) and the private matter (C R6) after the clash, which the tail
  agrees with; the order among the tail lines is not shown and follows "new after old".
* ``OPENING`` / ``outro``: S07 around the debate (L001-L003 before it as dialogue, L004 when it starts, L012-L015 after
  a win, L017-L019 after a loss: L016 is the loss line inside the debate).
* Staged data (``State.staged``, docs/debate-drama-v2.md): the same playback plus the drama (drama.py): the scenes,
  the staged system lines, the stage changes; ``staged_opening`` / ``staged_outro`` / ``staged_debate_steps``.

Speakers are string keys (``SPK_*``); a staging beat has no name plate (``""``).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import known as K
from .model import CATCH, OA, PA, State

SH, CE, AR = "SPK_SHEREFOX", "SPK_D01_CEDRIC", "SPK_ARTHUR"
MRS, BRI, MAR, IRE, INS = "SPK_MRS_HYDE", "SPK_BRIGGS", "SPK_MARTHA", "SPK_IRENE", "SPK_INSPECTOR_BASKERVILLE"
STAGE = ""

PRE_LINES = ("SCR_D01_S07_L001", "SCR_D01_S07_L002", "SCR_D01_S07_L003")     # dialogue before the debate
OPENING_SYS = "SCR_D01_S07_L004"                                               # when the debate starts
WIN_LINES = ("SCR_D01_S07_L012", "SCR_D01_S07_L013", "SCR_D01_S07_L014", "SCR_D01_S07_L015")
LOSS_LINES = ("SCR_D01_S07_L017", "SCR_D01_S07_L018", "SCR_D01_S07_L019")    # L016 is shown in the debate

ACTION_HINT = {OA.ATTACK: "TELL_D01_HINT_ASSERT", OA.FORCE: "TELL_D01_HINT_PUSH", OA.REBUT: "TELL_D01_HINT_REBUT",
               OA.PARRY: "TELL_D01_HINT_STALL"}
FOG = ("FOG_D01_1", "FOG_D01_2", "FOG_D01_3")
# only 06B refuted with the picked-up handkerchief (ch §12.0 BEAT_D01_REFUTED_1/2; design e62621f: 04C cannot be
# refuted)
KITCHEN_REFUTE = ("E07", ("06B",))

_PKG = Path(__file__).resolve().parents[4] / "source" / "localization" / "d01" / "strings_d01.json"


def package_keys() -> set[str]:
    """The D01 localization package's keys (the fallbacks below depend on which lines exist)."""
    return set(json.loads(_PKG.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class Step:
    who: str = ""     # speaker key of the spoken line ("" with a line = staging, no name plate)
    line: str = ""    # spoken line key (a scene row: its string id, or "<scene>:<line>" for a new line)
    sys: str = ""     # system line key
    # staged debate (docs/debate-drama-v2.md §5); the defaults keep every unstaged step as it was
    kind: str = ""    # "" an ordinary step / "scene" one row of a drama scene / "pick" a card she shows (entry)
    scene: str = ""   # kind "scene": the scene id
    row: int = 0      # kind "scene": the row's line number in the scene file
    staging: tuple = ()   # kind "scene": left, center, right, Cedric's face, light, fx
    args: tuple = ()  # ((placeholder, value), ...): values are string ids or literal numbers (staged only)

    def empty(self) -> bool:
        return not self.line and not self.sys and self.kind != "scene"


@dataclass
class Memo:
    """What the playback remembers across the rounds of one debate."""
    hints: set = field(default_factory=set)     # Arthur's hints already shown
    tells: dict = field(default_factory=dict)    # his tell lines shown per action (they take turns)
    clashed: bool = False                        # BEAT_D01_CLASH_* played (first clash only)
    hachiku: bool = False                        # 破竹 went up once (STATE_D01_ART_HACHIKU)
    shaken: bool = False                         # he was in 破防 once (STATE_D01_SHF_SHAKEN)
    psych_noted: bool = False                    # SYS_D01_PSYCH_NOTE shown
    privates: set = field(default_factory=set)   # private-matter claims announced (SYS_D01_PRIVATE)
    nobreak: bool = False                        # E7: SYS_D01_CHAIN_NOBREAK shown (once per debate)
    cut_opens: int = 0                           # E8: SHF_D01_CUT_OPEN_1 / _2 played (they take turns)
    key_open: bool = False                       # E8: SHF_D01_CUT_OPEN_3 played (the keystone, once per debate)
    drama: object = None                         # staged: drama.DramaState (created by the opening / first round)
    outro_from: str = ""                         # staged: a scene's line: continuation (the outro's first line)
    claim_scenes: bool = True                    # staged: claim-level scenes on (off: structural scenes only)


def outro(outcome: str) -> tuple[str, ...]:
    return WIN_LINES if outcome == "win" else LOSS_LINES


def outro_cue(outcome: str) -> str:
    return "postWin" if outcome == "win" else "postLose"


# ------------------------------------------------------------------------------------------------ the tell


def can_cut(s: State, card: str) -> bool:
    """A claim in this round's picker that shows as 正論 and breaks the card (ch §12.0 TELL_D01_HINT_NOCUT)."""
    brk = s.ch.breakers.get(card, ())
    return any(not v.soph and v.id in brk for v in K.claim_list(s) if not K.is_catch(v.id))


LAST_HINT, SLIP_HINT = "TELL_D01_HINT_LAST", "TELL_D01_HINT_SLIP"
KEY_HINT, NOCUT_HINT, FACT_HINT = "TELL_D01_HINT_KEY", "TELL_D01_HINT_NOCUT", "TELL_D01_HINT_FACT"
EVERY_TIME = (LAST_HINT, SLIP_HINT)
TELL_WORD = {OA.ATTACK: "ASSERT", OA.FORCE: "PUSH", OA.REBUT: "REBUT", OA.PARRY: "STALL"}


def tell_keys(keys: set, act) -> list[str]:
    """His own tell lines for an action (TELL_D01_<ACTION>_1, _2, ... as the package has them)."""
    word = TELL_WORD.get(act)
    out = []
    while word and f"TELL_D01_{word}_{len(out) + 1}" in keys:
        out.append(f"TELL_D01_{word}_{len(out) + 1}")
    return out


def hint(s: State, tell, memo: Memo) -> str | None:
    """Arthur's hint for the tell (rule items 1-6 above), not yet marked used."""
    clear = tell.clarity.value == "clear"
    cd = s.ch.cards.get(tell.card) if tell.card else None
    cands = []
    if s.endgame is not None:
        cands.append(LAST_HINT)
    if tell.partial:
        cands.append(SLIP_HINT)
    if cd is not None and cd.keystone:
        cands.append(KEY_HINT)
    if cd is not None and cd.is_lie and not can_cut(s, tell.card):
        cands.append(NOCUT_HINT)
    if cd is not None and cd.is_fact and cd.kind != "unfav":
        cands.append(FACT_HINT)
    if clear and tell.shown[0] in ACTION_HINT:
        cands.append(ACTION_HINT[tell.shown[0]])
    return next((k for k in cands if k in EVERY_TIME or k not in memo.hints), None)


def tell_lines(s: State, tell, memo: Memo, keys: set | None = None) -> list[tuple[str, str]]:
    """[(speaker, key)] shown with the tell of the round about to be chosen (state s, the AI's tell), in order.
    Marks the hint used and turns his tell line in `memo`."""
    if s.outcome or s.player_locked or tell is None:
        return []
    keys = package_keys() if keys is None else keys
    out: list[tuple[str, str]] = []
    if tell.clarity.value == "clear" and s.endgame is None:
        act = tell.shown[0]
        own = tell_keys(keys, act)
        if own:
            n = memo.tells.get(act, 0)
            memo.tells[act] = n + 1
            out.append((CE, own[n % len(own)]))
    if s.endgame is not None and s.endgame["card"] == "P05":
        out.append((AR, "BEAT_D01_LASTCARD_1"))
    h = hint(s, tell, memo)
    if h is not None:
        memo.hints.add(h)
        out.append((AR, h))
    if s.endgame is not None and s.endgame["dying"]:
        out.append((CE, "SCR_D01_S07_L010"))
    return out


# ------------------------------------------------------------------------------------------------ records

# staged ref events -> record kinds (fields kept as they are)
STAGED_RECORDS = {
    "stage_open": "stageOpen", "claim_noted": "noted", "claim_blocked": "refused", "rebut_void": "rebutVoid",
    "recall_void": "recallVoid", "claim_land": "claimLand", "claim_cut": "claimCut",
    "claim_dismantle": "claimDismantle", "thesis_void": "thesisVoid", "retract_card": "retractCard",
    "card_dropped": "cardDropped", "stage_end": "stageEnd", "keystone_break": "keyBreak",
    "round_limit": "roundLimit",
}


def records(events: list, before: State) -> list[dict]:
    """The engine's records (debate-engine-v2 §2.3) of a round's ref events, as dicts with `k` = the record kind;
    sub-records (redCrackRemoved, ronpaNode, lastCardRemoved, lastStandDestroyed, reverseRonpaNode) included."""
    ch = before.ch
    chain = [n.claim for n in before.player_chain]
    out: list[dict] = []
    for e in events:
        k = e["kind"]
        if k == "round":
            out.append({"k": "round"})
        elif k == "player_damage":
            out.append({"k": "pDmg", "amount": e["amount"], "cause": e["cause"], "hp": e["hp"]})
        elif k == "opp_damage":
            out.append({"k": "oDmg", "amount": e["amount"], "cause": e["cause"], "hp": e["hp"]})
        elif k == "opp_heal":
            out.append({"k": "oHeal", "before": e["before"], "after": e["hp"]})
        elif k == "heal_void":
            out.append({"k": "healVoid"})
        elif k == "reraise":
            out.append({"k": "reraise", "card": e["card"]})
        elif k == "psych_event":
            out.append({"k": "psych"})
        elif k == "opp_attach":
            out.append({"k": "oAttach", "card": e["card"]})
        elif k == "player_attach":
            f = e["factors"]
            prev = chain[-1] if "continuation" in f and chain else ""
            out.append({"k": "pAttach", "claim": e["claim"], "prev": prev})
            chain.append(e["claim"])
        elif k == "red_crack":
            out.append({"k": "redCrack"})
            out += [{"k": "redCrackRemoved"} for c in chain if c in e["removed"]]
            chain = [c for c in chain if c not in e["removed"]]
        elif k == "exposed":
            out.append({"k": "exposed"})
        elif k == "refuted":
            out.append({"k": "refuted", "claim": e["claim"], "line": e["line"], "reveals": e["reveals"]})
        elif k == "blocked":
            out.append({"k": "blocked"})
        elif k == "intercept":
            out.append({"k": "intercept", "claim": e["claim"], "card": e["card"], "ok": e["ok"],
                        "keystone": e.get("keystone", False), "parried": e.get("blocked_by_parry", False)})
        elif k == "broken":
            out.append({"k": "broken"})
        elif k == "dismantle":
            out.append({"k": "dismantle", "claim": e["claim"], "card": e["card"], "ok": e["ok"]})
        elif k == "stall":
            out.append({"k": "stall", "vs": e["vs"], "repeat": e["repeat"]})
        elif k == "guard_saved":
            out.append({"k": "guardSaved", "hp": e["hp"]})
        elif k == "hachiku":
            out.append({"k": "hachiku", "before": e["before"], "after": e["after"]})
        elif k == "shisshu":
            out.append({"k": "shisshu", "on": e["on"]})
        elif k == "threshold_crossed":
            out.append({"k": "crossed", "stat": e["stat"]})
        elif k == "debate_over":
            out.append({"k": "over", "outcome": e["outcome"], "reason": e["reason"]})
        elif k == "reverse_ronpa":
            out.append({"k": "reverseRonpa"})
            out += [{"k": "reverseRonpaNode"} for _ in e["chain"]]
        elif k == "ronpa":
            out.append({"k": "ronpa", "via": e["via"]})
            out += [{"k": "ronpaNode"} for _ in e["chain"]]
        elif k == "endgame":
            out.append({"k": "endgame", "trigger": e["trigger"]})
        elif k == "last_card":
            if e["cut"]:
                out.append({"k": "lastCard", "card": e["card"], "cut": True, "dying": False})
            elif e.get("dying"):
                out.append({"k": "lastCard", "card": e["card"], "cut": False, "dying": True})
            else:
                out.append({"k": "lastCard", "card": e["card"], "cut": False, "dying": False, "opp_hp": e["opp_hp"]})
                out += [{"k": "lastCardRemoved"} for c in chain if c in e["removed"]]
        elif k == "last_stand":
            out.append({"k": "lastStand", "ok": e["ok"], **({"hp": e["hp"]} if e["ok"] else {})})
            if e["ok"]:
                out += [{"k": "lastStandDestroyed"} for _ in e["destroyed"]]
        elif k == "rule3_armed":
            out.append({"k": "rule3Armed"})
        # -------- staged debate (debate-engine-v2 §9.2); never in the unstaged debate
        elif k == "recall_land":
            out.append({"k": "recall", "claim": e["claim"], "soph": e["soph"], "crack": e["crack"]})
            chain.append(e["claim"])
        elif k in STAGED_RECORDS:
            out.append({"k": STAGED_RECORDS[k], **{f: v for f, v in e.items() if f != "kind"}})
        else:
            raise ValueError(f"unmapped ref event {k}")
    return out


# ------------------------------------------------------------------------------------------------ one round


def _card_line(keys: set, card: str, part: str) -> str:
    """CARD_D01_<card>_<PART>; a 強辯 / 改口 line the package does not have falls back to the 立論 line. A
    retraction card X' (staged, §16.6) speaks the strings of its data `retract.loc` (drama.retract_loc): 立論 =
    X's 改口 line CARD_D01_X_RETRACT, 強辯 = CARD_D01_XR_PUSH; re-raised by 周旋 it says its 立論 line again."""
    if card.endswith("'"):
        from . import drama as D
        loc = D.retract_loc(card)
        return loc["push"] if part == "PUSH" and loc["push"] in keys else loc["state"]
    state = f"CARD_D01_{card}_STATE"
    if part == "STATE":
        return state
    k = f"CARD_D01_{card}_{part}"
    return k if k in keys else state


def _down_line(keys: set, s: State, card: str) -> str:
    if card.endswith("'"):              # a retraction card: retract.loc's down line (drama.retract_loc)
        from . import drama as D
        k = D.retract_loc(card)["down"]
        if k in keys:
            return k
    k = f"CARD_D01_{card}_DOWN"
    if k in keys:
        return k
    return "REACT_D01_FACT_SOPH_1" if s.ch.cards[card].is_fact else "REACT_D01_LIE_SOPH"


def _react(keys: set, claim: str, soph: bool, s: State) -> str:
    """His reaction to her link landing (§9): the claim's own, else the sophistry one, else the issue's."""
    if not K.is_catch(claim):
        for k in (f"REACT_D01_{claim}", f"REACT_D01_{claim}_1"):
            if k in keys:
                return k
    if soph:
        return "REACT_D01_SOPH"
    issue = s.ch.cards[claim.split(":")[1]].issue if K.is_catch(claim) else s.ch.claims[claim].issue
    return f"REACT_D01_ISSUE_{ {'機': 'OPP', '法': 'METHOD', '動': 'MOTIVE'}[issue] }"


def _claim_line(s: State, claim: str) -> str:
    if K.is_catch(claim):
        return f"CARD_D01_{claim.split(':')[1]}_CATCH"
    return f"CLM_D01_{claim}_LINE"


ISSUE_KEY = {"機": "OPP", "法": "METHOD", "動": "MOTIVE"}


def chain_issues(s: State, ids: list[str], cards: bool = False) -> list[str]:
    """E7: the issues a chain covers ({issues} of SYS_D01_CHAIN_READY / REV_READY): their ISSUE_D01_<x> keys in the
    order the chain first reaches them (ch §12.1 R8 機、法、動; §12.4 R6-R7 his chain F1 → L2 → F2: 法、機)."""
    out: list[str] = []
    for i in ids:
        if cards:
            iss = s.ch.cards[i].issue
        else:
            iss = s.ch.cards[i.split(":")[1]].issue if K.is_catch(i) else s.ch.claims[i].issue
        key = f"ISSUE_D01_{ISSUE_KEY[iss]}"
        if key not in out:
            out.append(key)
    return out


def link_key(keys: set, s: State, prev: str, claim: str) -> str:
    """Her 承接 line (ch §8) when her link follows `prev`: LINK_D01_<prev>_<claim>; a pair the table marks ↔ (both
    directions in ch.continuations) has one line for both orders (E7: 03A after 02A and 02A after 03A alike)."""
    if not prev:
        return ""
    k = f"LINK_D01_{prev}_{claim}"
    if k in keys:
        return k
    rev = f"LINK_D01_{claim}_{prev}"
    both = (prev, claim) in s.ch.continuations and (claim, prev) in s.ch.continuations
    return rev if both and rev in keys else ""


def excl_other(s: State, claim: str | None) -> str | None:
    """E7 (ch §7 互斥表): the claim of her public record that `claim` contradicts (the red crack), the earliest
    record entry when there are two; None for none."""
    if not claim or K.is_catch(claim):
        return None
    excl = set(s.ch.claims[claim].exclusive)
    return next((r.claim for r in s.record if r.claim in excl), None)


def excl_keys(claim: str, other: str) -> tuple[str, str]:
    """EXCL_D01_<a>_<b>_CATCH / _SELL, the pair in id order (ch §7)."""
    a, b = sorted((claim, other))
    return f"EXCL_D01_{a}_{b}_CATCH", f"EXCL_D01_{a}_{b}_SELL"


CUT_OPEN = ("SHF_D01_CUT_OPEN_1", "SHF_D01_CUT_OPEN_2")
CUT_OPEN_KEY = "SHF_D01_CUT_OPEN_3"


def cut_open(memo: Memo, keystone: bool) -> str:
    """E8 (design ruling): Sherefox's opener before her claim line when her cut lands in a normal round. The keystone
    (L2) gets _3 the first time; every other landed cut takes _1 and _2 in turn, from _1. Marks it in `memo`."""
    if keystone and not memo.key_open:
        memo.key_open = True
        return CUT_OPEN_KEY
    k = CUT_OPEN[memo.cut_opens % len(CUT_OPEN)]
    memo.cut_opens += 1
    return k


def nobreak_now(s: State, recs: list, s2: State) -> bool:
    """E7 (design ruling): her link landed and her chain is long enough for a Break, but he is not in 破防 (at the end
    of the round, when the Break is judged), so no Break."""
    return (any(r["k"] == "pAttach" for r in recs) and len(s2.player_chain) >= s.ch.ronpa_len
            and s2.broken_until < s.round)


def round_steps(s: State, pa, oa, ev: list, s2: State, memo: Memo, keys: set | None = None) -> list[Step]:
    """The steps the screen shows for one round (state s, player action pa, opponent action oa as resolved, ref events
    ev, state after s2), in order. Updates `memo` (the once-per-debate lines). Staged data: also the drama
    (docs/debate-drama-v2.md)."""
    if keys is None:
        keys = staged_keys() if s.staged else package_keys()
    ch = s.ch
    recs = records(ev, s)
    mode = "endgame" if s.endgame is not None else "laststand" if s.player_locked else "normal"
    claim = pa.claim
    if claim == CATCH:
        claim = f"{CATCH}:{s.catch_card}"
    view = K.view(s, claim) if claim else None
    soph = bool(view and view.soph)
    psych = bool(view and view.psych_card)
    crack = bool(view and view.red_crack)
    carried = set(s.loadout.carried)
    over = s2.outcome is not None
    dying_next = bool(s2.endgame and s2.endgame["dying"])
    lc_card = s.endgame["card"] if s.endgame else None
    first_p1 = claim in ("P1A", "P1B") and not any(r.claim in ("P1A", "P1B") for r in s.record)
    appraisal_soph = bool(claim and not K.is_catch(claim) and soph and
                          any(k in s.known and k in ch.appraisals for k in ch.claims[claim].conflicts))
    st = _Staged(s, ev, s2, memo, keys) if s.staged else None
    steps: list[Step] = []
    pat = False                      # our link landed earlier this round (CLASH)
    int_blk = False                  # the cut was barred by last round's sidestep
    for i, r in enumerate(recs):
        k = r["k"]
        nx = recs[i + 1] if i + 1 < len(recs) else {"k": ""}
        pre: list[Step] = []
        post: list[Step] = []
        who = line = sysk = ""
        # -------- the record's main lines (tools/gen_debui_v2.py speech / sysl, first match)
        if k == "round" and st is not None and st.held:
            # §16.4: a noted / refused round: she says the claim and the host stops her; the claim is not said, so
            # none of the claim's own beats (red crack, 09A, sophistry, P1) play (SPEC-QUESTION D13)
            if claim:
                who, line = SH, _claim_line(s, claim)
        elif k == "round":
            if crack:
                pre.append(Step(AR, "BEAT_D01_REDCRACK_1"))
            if claim == "09A":
                pre.append(Step(AR, "BEAT_D01_09A_1"))
            if mode == "endgame" and not s.endgame["dying"]:
                pre.append(Step(sys="SCR_D01_S07_L011"))
            # staged: prefix + scene for the claim, anchored here where she says it (SPEC-QUESTION D5)
            scene = st.claim_scene(claim) if st is not None else None
            if scene:
                pre += scene[0]
            cut = next((x for x in recs if x["k"] == "intercept" and x["ok"]), None)
            if mode == "normal" and cut is not None and not (scene and scene[1]):   # E8: right before her line
                pre.append(Step(SH, cut_open(memo, ch.cards[cut["card"]].keystone)))
            if scene and scene[1]:          # the scene replaces her line (and opens with it)
                pre += scene[1]
            elif claim:
                who, line = SH, _claim_line(s, claim)
            elif pa.kind == PA.STALL:
                who, line = SH, FOG[(s.round - 1) % 3]
            if claim == "06B" and "E07" in carried:
                post.append(Step(AR, "BEAT_D01_SOPH_06B_1"))
            elif claim == "06C":
                post.append(Step(AR, "BEAT_D01_SOPH_06C_1"))
            elif appraisal_soph:
                post.append(Step(AR, "BEAT_D01_SOPH_03C_1"))
            if first_p1:
                post.append(Step(STAGE, "BEAT_D01_P1A_1"))
        elif k == "pAttach":
            pat = True
            c = r["claim"]
            link = link_key(keys, s, r["prev"], c)
            if st is not None and st.scene_played:
                pass                        # the scene holds her line and their reactions
            elif link:
                who, line = SH, link
            else:
                who, line = CE, _react(keys, c, soph, s)
            sysk = "SYS_D01_ATTACH"
            if c == "09A":
                pre.append(Step(IRE, "REACT_D01_09A_3"))
                post.append(Step(MRS, "REACT_D01_09A_2"))
            if first_p1:
                post.append(Step(AR, "BEAT_D01_P1A_2"))
            if c == "02C":
                post.append(Step(MRS, "BEAT_D01_02C_1"))
            if c == "07A":
                post += [Step(MAR, "BEAT_D01_07A_1"), Step(BRI, "BEAT_D01_07A_2")]
            if soph and not psych:      # E5: a sophistry link landed (a psych card leaves no crack)
                post.append(Step(sys="SYS_D01_CRACK"))
            nob = nobreak_staged(s, recs, s2) if st is not None else nobreak_now(s, recs, s2)
            if not memo.nobreak and nob:     # E7: once per debate
                memo.nobreak = True
                post.append(Step(sys="SYS_D01_CHAIN_NOBREAK"))
        elif k == "broken":             # E5: his first 破防 of the debate
            if not memo.shaken:
                memo.shaken = True
                who, line = SH, "STATE_D01_SHF_SHAKEN"
        elif k == "oAttach":
            card = r["card"]
            who, line = CE, _card_line(keys, card, "PUSH" if oa.kind == OA.FORCE else "STATE")
            if ch.cards[card].kind == "unfav":
                sysk = "SYS_D01_SLIP_NODMG"
        elif k == "reraise":
            # staged: after a scene whose next is do:break, his 周旋 / retraction line does not play (the scene
            # ends the moment; 22_debate_drama.md, design 9d3db8f); the system lines stay
            if not (st is not None and st.break_scene):
                who, line = CE, _card_line(keys, r["card"], "RETRACT")
        elif k == "refuted":
            who, line = CE, r["line"]
            if r["reveals"]:
                sysk = "SYS_D01_NOW_KNOWN"
            via = next((v for v, ln in ch.claims[r["claim"]].opp_refute if ln == r["line"]), None)
            if via == KITCHEN_REFUTE[0] and r["claim"] in KITCHEN_REFUTE[1]:
                post += [Step(BRI, "BEAT_D01_REFUTED_1"), Step(MAR, "BEAT_D01_REFUTED_2")]
            if via in ch.evidence:
                post += [Step(SH, "BEAT_D01_REFUTED_3"), Step(AR, "BEAT_D01_REFUTED_4")]
        elif k == "intercept":
            int_blk = r["parried"]
            if r["ok"]:
                if not (st is not None and st.scene_played):
                    who, line = CE, _knocked(keys, s, r, soph)
                cd = ch.cards[r["card"]]
                if r["keystone"]:
                    sysk = "SYS_D01_KEY_BREAK"
                elif cd.keystone and st is not None:     # staged: why the keystone did not break him
                    sysk = "SYS_D01_SEG_KEY_FINAL" if s.in_final() else "SYS_D01_SEG_KEY_STAGE"
                elif cd.keystone:
                    sysk = "SYS_D01_KEY_NORMAL"
                elif cd.is_fact:
                    sysk = "SYS_D01_DENY_FACT"
        elif k == "dismantle":
            if r["ok"]:
                if not (st is not None and st.scene_played):
                    who, line = CE, _knocked(keys, s, r, soph)
                if ch.cards[r["card"]].is_fact:
                    sysk = "SYS_D01_DENY_FACT"
                elif ch.cards[r["card"]].keystone and st is not None:   # staged: the keystone dismantled
                    sysk = ("SYS_D01_SEG_KEY_TOPPLE" if st.broke else
                            "SYS_D01_SEG_KEY_FINAL" if s.in_final() else "SYS_D01_SEG_KEY_STAGE")
        elif k == "blocked":
            who, line, sysk = CE, "REACT_D01_BLOCK", "SYS_D01_BLOCKED"
        elif k == "oDmg":
            cause = r["cause"]
            if cause == "whiff":
                who, line = CE, "REACT_D01_FOOLED"
                if pa.kind == PA.DISMANTLE:
                    sysk = "SYS_D01_OPP_REBUT_MISS"
            elif cause == "intercept":
                sysk = ("SYS_D01_CUT_SOPH" if soph else
                        "SYS_D01_CUT_PUSH" if r["amount"] > 20 else "SYS_D01_CUT_OK")
                if claim == "07A":
                    post += [Step(MAR, "BEAT_D01_07A_1"), Step(BRI, "BEAT_D01_07A_2")]
            elif cause == "dismantle":
                sysk = "SYS_D01_DISMANTLE"
        elif k == "guardSaved":
            who, line, sysk = AR, "STATE_D01_ART_COVER", "SYS_D01_COVER"
        elif k == "hachiku":
            if r["after"] > r["before"]:
                who, line = SH, f"STATE_D01_SHF_HACHIKU_{min(3, r['after'])}"
                if not memo.hachiku:        # E5: the first time 破竹 goes up in this debate
                    memo.hachiku = True
                    post.append(Step(AR, "STATE_D01_ART_HACHIKU"))
        elif k == "ronpa":
            if r["via"] == "chain":     # E7: the Break by chain length and issues (a keystone Break: KEY_BREAK)
                pre.append(Step(sys="SYS_D01_SEG_CHAIN_READY" if st is not None else "SYS_D01_CHAIN_READY"))
            who, line = SH, "STATE_D01_SHF_BREAK"
            if not over:
                sysk = "SCR_D01_S07_L005"
        elif k == "reverseRonpa":
            pre.append(Step(sys="SYS_D01_REV_READY"))     # E7: right before SYS_D01_REVERSE
            who, line, sysk = CE, "BEAT_D01_REVERSE_1", "SYS_D01_REVERSE"
        elif k == "lastCard":
            if r["cut"]:
                who, line, sysk = CE, _down_line(keys, s, r["card"]), "SYS_D01_CUT_WIN"
            elif not r["dying"] and nx["k"] != "lastCardRemoved":
                post += _after_last_card(over)
        elif k == "lastCardRemoved":
            if nx["k"] != "lastCardRemoved":
                sysk = "SYS_D01_LASTCARD_REMOVE"
                post += _after_last_card(over)
        elif k == "lastStand":
            if r["ok"]:
                sysk = "SYS_D01_LASTSTAND_OK"
            else:
                who, line, sysk = CE, "BEAT_D01_LASTSTAND_FAIL_1", "SYS_D01_LASTSTAND_FAIL"
        elif k == "crossed":
            sysk = "SYS_D01_PSYCH_CROSS"
            if r["stat"] == "G":
                who, line = AR, "BEAT_D01_GUILT_1"
            elif r["stat"] == "A":
                who, line = CE, "BEAT_D01_ANGER_1"
            elif r["stat"] == "P":          # E5: he is cornered (困獸)
                post.append(Step(AR, "STATE_D01_ART_CORNERED"))
        elif k == "stall":
            who, line = CE, "REACT_D01_FOGGED"
            if r["vs"] == "rebut" and not r["repeat"]:
                sysk = "SYS_D01_FOOLED"
        elif k == "oHeal":
            sysk = "SYS_D01_STALL_HEAL"
        elif k == "shisshu":
            if r["on"]:
                sysk = "SYS_D01_BREACH_HINT"
                post += [Step(SH, "STATE_D01_SHF_BREACHED"), Step(AR, "STATE_D01_ART_BREACHED")]
        elif k == "endgame":
            if r["trigger"] == "zero" and not over:
                sysk = "SCR_D01_S07_L006"
            if dying_next and not over:
                post.append(Step(sys="SCR_D01_S07_L009"))
        elif k == "healVoid":   # his last card's recovery voided by 困獸 (a sidestep's voided heal has no line)
            if mode == "endgame" and not over:
                sysk = "SYS_D01_LASTCARD_CORNERED"
        elif k == "over":
            if r["reason"] == "surrender":
                pre += [Step(sys="SCR_D01_S07_L007"), Step(CE, "SCR_D01_S07_L008")]
            if r["reason"] == "round_limit":
                sysk = "UI_V2_TIME_UP"
                if r["outcome"] == "loss":
                    post.append(Step(sys="SCR_D01_S07_L016"))
            elif r["reason"] == "second_zero":
                sysk = "SYS_D01_ZERO_WIN"
            elif r["outcome"] == "win":
                sysk = "SYS_D01_WIN"
            else:
                sysk = "SCR_D01_S07_L016"
        elif k == "pDmg":
            cause = r["cause"]
            act = pa.kind
            if cause == "argument" and act == PA.STALL:
                sysk = "SYS_D01_FOG_TAKE"
            elif cause == "argument" and pat:
                sysk = "SYS_D01_CLASH"
                if not memo.clashed:
                    memo.clashed = True
                    pre += [Step(CE, "BEAT_D01_CLASH_1"), Step(SH, "BEAT_D01_CLASH_2")]
            elif cause == "exposed":
                sysk = "SYS_D01_EXPOSED"
            elif cause == "refuted":
                sysk = "SYS_D01_REFUTED"
            elif cause == "contradiction" and st is not None and st.in_recall:
                # staged: the recalled claim pays its red crack (§16.13) with the lines of a landing: Arthur's
                # warning, the contradiction pair, the system line
                sysk = "SYS_D01_REDCRACK"
                rc = st.recalled
                pre.append(Step(AR, "BEAT_D01_REDCRACK_1"))
                other = excl_other(s2, rc)      # the public record now (this round's claim included)
                ck, sk = excl_keys(rc, other) if other else ("", "")
                if other and ck in keys:        # a pair without lines would play none (every D01 pair has them)
                    pre += [Step(CE, ck), Step(SH, sk)]
            elif cause == "contradiction":
                sysk = "SYS_D01_REDCRACK"
                other = excl_other(s, claim)    # E7 (ch §7): he catches the contradiction, she hard-sells
                if other:
                    ck, sk = excl_keys(claim, other)
                    if st is None or ck in keys:    # staged: a pair without lines plays none (D01: none missing)
                        pre += [Step(CE, ck), Step(SH, sk)]
            elif cause == "whiff" and act == PA.INTERCEPT and nx["k"] == "oDmg":
                sysk = "SYS_D01_BOTH_REBUT"
            elif cause == "whiff" and act == PA.INTERCEPT and nx["k"] in ("oHeal", "healVoid"):
                sysk = "SYS_D01_CUT_EMPTY"
            elif cause == "whiff" and act == PA.INTERCEPT and nx["k"] == "oAttach" and int_blk:
                sysk = "SYS_D01_CUT_SEALED"
            elif (cause == "whiff" and act == PA.INTERCEPT and nx["k"] == "oAttach") or cause == "bad_cut":
                sysk = "SYS_D01_MISS_WRONG"
            elif cause == "whiff" and act == PA.DISMANTLE and nx["k"] == "dismantle":
                fact = ch.cards[nx["card"]].is_fact
                sysk = "SYS_D01_TOPPLE_MISS_FACT" if fact and not soph else "SYS_D01_TOPPLE_MISS_WRONG"
            elif cause == "fact_miss":
                sysk = "SYS_D01_MISS_FACT"
            elif cause == "stalemate" and act == PA.STALL:
                sysk = "SYS_D01_FOG_STALL"
            elif cause == "stall_repeat":
                sysk = "SYS_D01_FOG_REPEAT"
            elif cause == "dying":
                sysk = "SYS_D01_DESPERATE_HIT"
            elif cause == "last_card":
                pre.append(Step(CE, _card_line(keys, lc_card, "STATE")))
                if lc_card == "P05":
                    if s.cracks >= 1:
                        pre += [Step(CE, "BEAT_D01_LASTCARD_4"), Step(INS, "BEAT_D01_LASTCARD_2")]
                    else:
                        pre.append(Step(INS, "BEAT_D01_LASTCARD_3"))
                if over or nx["k"] == "healVoid":
                    sysk = "SYS_D01_LASTCARD_NOHEAL"
                elif nx["k"] == "lastCard":
                    sysk = "SYS_D01_LASTCARD_HIT"
        elif st is not None and (k in STAGED_RECORDS.values() or k == "recall"):
            pre, (who, line, sysk), post = st.record(r, recs[i + 1:])
        main = Step(who, line, sysk)
        if st is not None:
            chunk = [x if x.args or not x.sys else replace(x, args=_sys_args(r, recs, i, x.sys, s, s2, claim))
                     for x in pre + [main] + post]
            steps += st.emit(chunk)
        else:
            steps += pre + [main] + post
    # tail (after the last record): 破竹 held (E4: ≥ 1 layer, no layer added, not reset; a normal round the debate
    # goes on after); E5: the first psych card of the debate, a private matter said (once per claim), cover set and
    # not triggered (a normal round the debate goes on after)
    # staged: the tail goes before the stage's end (it is about the round; SPEC-QUESTION D15), and a noted /
    # refused round's claim is not said (no psych note, no private matter)
    tail: list[Step] = []
    said = not (st is not None and st.held)
    if mode == "normal" and not over and s.hachiku >= 1 and s2.hachiku == s.hachiku:
        tail.append(Step(sys="SYS_D01_HACHIKU_KEEP"))
    if said and psych and not memo.psych_noted:
        memo.psych_noted = True
        tail.append(Step(sys="SYS_D01_PSYCH_NOTE"))
    if said and claim and not K.is_catch(claim) and ch.claims[claim].private and claim not in memo.privates:
        memo.privates.add(claim)
        tail.append(Step(sys="SYS_D01_PRIVATE", args=_private_args(ch, claim) if st is not None else ()))
    if mode == "normal" and not over and pa.guard and not any(r["k"] == "guardSaved" for r in recs):
        tail.append(Step(sys="SYS_D01_COVER_WASTED"))
    if st is not None:
        at = len(steps) if st.tail_at is None else st.tail_at
        steps[at:at] = tail
        st.done()
    else:
        steps += tail
    return [x for x in steps if not x.empty()]


def _knocked(keys: set, s: State, r: dict, soph: bool) -> str:
    """His line when her cut / dismantle knocks his link down: a fact (only sophistry does that), a lie by
    sophistry, the claim's own cut line (cuts only), else the card's knocked-down line."""
    card = r["card"]
    if s.ch.cards[card].is_fact:
        return "REACT_D01_FACT_SOPH_1" if s.round % 2 == 1 else "REACT_D01_FACT_SOPH_2"
    if soph:
        return "REACT_D01_LIE_SOPH"
    cut = f"CUT_D01_{r['claim']}_{card}"
    if r["k"] == "intercept" and cut in keys:
        return cut
    return _down_line(keys, s, card)


def _after_last_card(over: bool) -> list[Step]:
    out = [Step(SH, "BEAT_D01_LASTCARD_5")]
    if not over:
        out.append(Step(AR, "BEAT_D01_LASTCARD_6"))
    return out


def debate_steps(rounds: list, tells: list, keys: set | None = None) -> list[dict]:
    """The whole debate: per round {'tell': [(speaker, key)], 'steps': [Step]}; `rounds` = [(state before, pa,
    oa)], `tells` = the AI's tell shown for each round (None in the §7.5 round). The opening step (L004) is not
    included (OPENING_SYS)."""
    from .resolve import resolve_round
    keys = package_keys() if keys is None else keys
    memo = Memo()
    out = []
    for (s, pa, oa), tl in zip(rounds, tells):
        s2, ev = resolve_round(s, pa, oa)
        tell = tell_lines(s, tl, memo, keys)
        out.append({"tell": tell, "steps": round_steps(s, pa, oa, ev, s2, memo, keys)})
    return out


# ================================================================================================ staged debate
# docs/debate-drama-v2.md (00_core_rules.md §16, rules 0.7.2; v2/22_debate_drama.md; data ref/data/d01s_drama/).
# Active when the chapter data has `acts` (State.staged); the unstaged playback above is untouched.
# SPEC-QUESTION D16: Arthur's warning before 09A (BEAT_D01_09A_1) and his sophistry hints stay around a scene.
# Staged system lines (design 9d3db8f): SYS_D01_SEG_KEY_STAGE / _KEY_FINAL replace KEY_NORMAL, SYS_D01_SEG_KEY_TOPPLE
# is the dismantling keystone break, SYS_D01_SEG_CHAIN_READY replaces CHAIN_READY. A string id that is in
# acts_strings.csv takes its text from there in the staged debate (REACT_D01_12A: the new 12A).

SEG_RESULT = {"won_thesis": "UI_V2_SEG_RESULT_WIN_CUT", "won_links": "UI_V2_SEG_RESULT_WIN_LINKS",
              "held": "UI_V2_SEG_RESULT_LOSE"}
ENTRY_PRE = PRE_LINES[:1]        # ch 0.3: S07 L001, then the entry exchange (L002 and L003 are not played)
SCRIPT_SPEAKERS = {"系統": None, "旁白（亞瑟筆記）": STAGE, "亞瑟": AR, "巴斯克維爾": INS, "塞德里克": CE,
                   "Sherefox": SH}


def staged_keys() -> set:
    """Every string id the staged playback may name: the package, acts_strings.csv and ui_strings_d01.csv."""
    from . import drama as D
    return set(D.load().keys)


def nobreak_staged(s: State, recs: list, s2: State) -> bool:
    """E7 in the staged debate: her link landed in the final stage, the links a break needs are there (§16.7: by
    stages won; none -> no break at all), and he is not off guard. No line before the final stage (no break there)."""
    a = s.ch.acts
    if not (s.in_final() and any(r["k"] == "pAttach" for r in recs)):
        return False
    need = a.break_need.get(s2.stages_won)
    return need is not None and s2.links_from(a.final) >= need and s2.broken_until < s.round


def break_line(s2: State) -> Step:
    """The final stage's break requirement (UI_V2_SEG_BREAK_*): since 16.14 no playback step; Arthur's advice when the
    player asks him on the choosing screen of a final-stage round (advice)."""
    a = s2.ch.acts
    if s2.stages_won >= a.n:
        return Step(sys="UI_V2_SEG_BREAK_ALL")
    if a.break_need.get(s2.stages_won) is None:
        return Step(sys="UI_V2_SEG_BREAK_NONE")
    return Step(sys="UI_V2_SEG_BREAK_SOME", args=(("n", str(s2.links_from(a.final))),))


def _private_args(ch, claim: str) -> tuple:
    who = ch.private_favour.get(claim, ("", 0))[0]
    return (("person", f"SPK_{who.upper()}" if who else ""),)


def _template(key: str) -> str:
    return _texts().get(key, "") if key else ""


_TEXTS: dict = {}


def _texts() -> dict:
    """zh-TW text of every string id (acts_strings.csv overrides the package: the new 12A line)."""
    if not _TEXTS:
        from . import drama as D
        dr = D.load()
        _TEXTS.update({k: v[0] for k, v in dr.ui.items()})
        _TEXTS.update({k: v[0] for k, v in D.package_strings().items()})
        _TEXTS.update({k: v[0] for k, v in dr.strings.items()})
    return _TEXTS


def _num(x: float) -> str:
    return f"{max(0.0, round(x, 2)):.2f}".rstrip("0").rstrip(".")


def _whole(x: float) -> str:
    """A credibility / damage number in a staged system line: a whole number, rounded half up, never below 0 (as the
    staged screen's gauges)."""
    return str(max(0, math.floor(x + 0.5)))


def gauges_at(recs: list, i: int, s: State, s2: State) -> tuple[float, float]:
    """(her credibility, his credibility) once records 0..i of the round have played: a system line shows the
    credibility as it is at its record, never a later value of the round (docs/flows.md §4.12 E3, planner ruling on
    the staged fuzz's finding: an earlier line must not reveal a later lock at 1 or a later cost). They follow the
    records as the screen's gauges do: pDmg / guardSaved / a last stand that lands set hers, oDmg / oHeal / his last
    card's recovery his; a break or the endgame (ronpa / endgame) lock him at the engine's value after the round."""
    me, opp = s.player_hp, s.opp_hp
    for r in recs[:i + 1]:
        k = r["k"]
        if k in ("pDmg", "guardSaved") or k == "lastStand" and r["ok"]:
            me = r["hp"]
        elif k == "oDmg":
            opp = r["hp"]
        elif k == "oHeal":
            opp = r["after"]
        elif k == "lastCard" and "opp_hp" in r:
            opp = r["opp_hp"]
        elif k in ("ronpa", "endgame"):
            opp = s2.opp_hp
    return me, opp


def _sys_args(r: dict, recs: list, i: int, sysk: str, s: State, s2: State, claim: str | None) -> tuple:
    """Staged only: the values of the system line's placeholders that the records give (for the generated
    route text; the screen fills them itself, docs/flows.md §4.12). Values are string ids or literal numbers.
    Credibilities are the values at the line's record (gauges_at), not the round's end."""
    tpl = _template(sysk)
    if "{" not in tpl:
        return ()
    k = r["k"]
    nx = recs[i + 1] if i + 1 < len(recs) else {}
    ch = s.ch
    me, opp = gauges_at(recs, i, s, s2)
    # {hp} / {hp_p}: the record's own value (pDmg, oDmg, guardSaved, a last stand that lands), his credibility on the
    # stall record (SYS_D01_FOOLED: his rebuttal whiffed, −5), else hers at that point (SYS_D01_SLIP_NODMG on oAttach)
    hp = r["hp"] if "hp" in r else opp if k == "stall" else me
    # {hp_o}: his credibility at that point; his last card's hit (the pDmg record) names the recovery that follows it
    hp_o = nx["opp_hp"] if k == "pDmg" and r["cause"] == "last_card" and "opp_hp" in nx else opp
    a: dict = {"name": "SPK_D01_CEDRIC", "hp_p": _whole(hp), "hp_o": _whole(hp_o), "c": str(s2.cracks)}
    if "{hp}" in tpl:
        a["hp"] = _whole(hp)
    if "amount" in r:
        a["dmg"] = _whole(r["amount"])
        a["dmg_o"] = _whole(r["amount"])
    if k == "pAttach" and nx.get("k") == "oDmg":
        a["dmg"] = _whole(nx["amount"])
        cl = r["claim"]
        iss = ch.cards[cl.split(":")[1]].issue if K.is_catch(cl) else ch.claims[cl].issue
        a["issue"] = f"ISSUE_D01_{ISSUE_KEY[iss]}"
    if k == "oHeal":
        a["hp_before"], a["hp_after"] = _whole(r["before"]), _whole(r["after"])
    pd = next((x for x in recs if x["k"] == "oDmg" and x["cause"] == "argument"), None)
    if pd is not None:
        a["dmg_p"] = _whole(pd["amount"])
    if k in ("noted", "refused", "recall"):
        a["claim"] = f"CLM_D01_{r['claim']}"
    elif claim and not K.is_catch(claim):
        a["claim"] = f"CLM_D01_{claim}"
    if "{n}" in tpl:
        if sysk.startswith("SYS_D01_CHAIN"):
            a["n"] = str(len(s2.player_chain))
        elif sysk == "SYS_D01_REV_READY":
            a["n"] = str(len(s.opp_chain) + 1)
        elif sysk == "SYS_D01_LASTCARD_REMOVE":
            a["n"] = str(sum(1 for x in recs if x["k"] == "lastCardRemoved"))
    if "{issues}" in tpl and sysk == "SYS_D01_CHAIN_READY":
        a["issues"] = tuple(chain_issues(s2, [n.claim for n in s2.player_chain]))
    if "{node}" in tpl and sysk == "SYS_D01_DISMANTLE":
        d = next((x for x in recs if x["k"] == "dismantle"), None)
        if d is not None:
            c = d["card"]
            if c.endswith("'"):
                from . import drama as D
                a["node"] = D.retract_loc(c)["label"]
            else:
                a["node"] = f"CARD_D01_{c}"
    return tuple((p, a[p]) for p in sorted(a) if "{" + p + "}" in tpl)


class _Staged:
    """One staged round's drama: the claim's scene, the stage records, the removed default lines, the flags."""

    def __init__(self, s: State, ev: list, s2: State, memo: Memo, keys: set):
        from . import drama as D
        self.D = D
        self.dr = D.load()
        if memo.drama is None:
            memo.drama = D.new_state(self.dr)
        self.ds = memo.drama
        self.memo, self.s, self.s2, self.keys = memo, s, s2, keys
        self.ds.round = s.round
        kinds = [e["kind"] for e in ev]
        self.held = any(k in ("claim_noted", "claim_blocked") for k in kinds)
        self.ds.held = 1 if self.held else 0
        self.recalled = next((e["claim"] for e in ev if e["kind"] == "recall_land"), "")
        self.broke = "keystone_break" in kinds
        self.claim_ev = next((e for e in ev if e["kind"] in D.CLAIM_EVENTS), None)
        self.scene_played = False      # a land / cut / dismantle scene replaces the exchange this round
        self.break_scene = False       # that scene's next is do:break (his 周旋 / retraction line is not played)
        self.claim_scenes = memo.claim_scenes
        self.removed: set = set()      # default lines (keys) the round's scenes replace
        self.in_recall = False         # records after the stage opening belong to the recalled claim
        self.tail_at = None
        self.count = 0
        ch = s.ch
        self.base = D.Ctx("", opp_hp=s.opp_hp, opp_max=ch.opp_max_hp, off_guard=s.broken_now(),
                          player_pct=s2.player_hp / ch.player_max_hp, opp_pct=s2.opp_hp / ch.opp_max_hp)

    # ---- plays -> steps
    def steps_of(self, plays: list) -> list[Step]:
        out: list[Step] = []
        for p in plays:
            if p.kind == "scene":
                out += [Step(x.who, x.key or x.ident, kind="scene", scene=x.scene, row=x.line, staging=x.staging,
                             args=x.args) for x in p.rows]
            elif p.kind == "claim_line":
                out.append(Step(SH, _claim_line(self.s, p.key)))
            elif p.kind == "line":
                self.memo.outro_from = p.key
        return out

    def play(self, event: str, **kw) -> list:
        ctx = replace(self.base, event=event, **kw)
        return self.D.play_event(self.dr, self.ds, ctx, self.recalled, self.broke, claim_scenes=self.claim_scenes)

    def claim_scene(self, claim) -> tuple | None:
        """At the round record: (prefix steps, scene steps) for the round's claim event (look-ahead)."""
        e = self.claim_ev
        if e is None:
            return None
        plays = self.play(e["kind"], claim=e["claim"], card=e.get("card", ""))
        pre: list[Step] = []
        scene: list[Step] = []
        for p in plays:
            if p.kind != "scene":
                self.steps_of([p])
            elif self.dr.by_name[p.scene].kind == "prefix":
                pre += self.steps_of([p])
            else:
                scene += self.steps_of([p])
                self.scene_played = True
                row = self.dr.by_name[p.scene]
                self.break_scene |= row.next_kind == "do" and row.next_arg == "break"
                self.removed |= {x.key for x in p.rows if x.key}
                self.removed |= set(self.D.EXTRA_REPLACED.get(p.scene, ()))
        return pre, scene

    # ---- staged records
    def record(self, r: dict, rest: list):
        D, ds, k = self.D, self.ds, r["k"]
        pre: list[Step] = []
        post: list[Step] = []
        who = line = sysk = ""
        ev = {"kind": {v: kk for kk, v in STAGED_RECORDS.items()}.get(k, "recall_land"), **r}
        D.apply_event(self.dr, ds, ev)
        if k == "noted":
            pre = self.steps_of(self.play("claim_noted", claim=r["claim"]))
            sysk = "SYS_D01_SEG_NOTED"
        elif k == "refused":
            pre = self.steps_of(self.play("claim_refused", claim=r["claim"], topic_closed=r["belongs"] < r["stage"]))
            sysk = "SYS_D01_SEG_BLOCKED"
        elif k == "stageEnd":
            if self.tail_at is None:
                self.tail_at = self.count
            # the host announces the result in the scene; the system line follows (design 9d3db8f)
            # 16.14 (design 1403865): only the host says who is right (the scene); no result line, the notebook
            # gets a "done" line instead (UI_V2_SEG_NOTE_DONE_*, the screen's notebook, not a step)
            pre = self.steps_of(self.play("stage_end", stage_won=r["won"], thesis_broken=r["thesis_broken"]))
        elif k == "stageOpen":
            # the opening scene (no title card since 16.14); the final stage's break requirement is no step any
            # more: Arthur says it when asked (break_line, the screen's ask-Arthur button)
            post = self.steps_of(self.play("stage_open"))
            self.in_recall = bool(self.recalled)
        elif k == "recall":                            # SPEC-QUESTION D14: the lines of a claim said now
            sysk = "SYS_D01_SEG_RECALLED"
            c = self.s.ch.claims[r["claim"]]
            if r["soph"] and not c.psych_card:
                post.append(Step(sys="SYS_D01_CRACK"))
            if c.psych_card and not self.memo.psych_noted:
                self.memo.psych_noted = True
                post.append(Step(sys="SYS_D01_PSYCH_NOTE"))
            if c.private and r["claim"] not in self.memo.privates:
                self.memo.privates.add(r["claim"])
                post.append(Step(sys="SYS_D01_PRIVATE", args=_private_args(self.s.ch, r["claim"])))
        elif k == "roundLimit":
            plays = self.play("round_limit")
            post = self.steps_of(plays)
            if post:
                self.removed |= set(D.EVENT_REPLACED["round_limit"])
        return pre, (who, line, sysk), post

    def emit(self, chunk: list[Step]) -> list[Step]:
        """Blank the replaced default lines (not scene rows), then set the excuse flags of what plays."""
        out = []
        for j, x in enumerate(chunk):
            if x.kind != "scene" and (x.line in self.removed or x.sys in self.removed):
                x = replace(x, line="" if x.line in self.removed else x.line,
                            who="" if x.line in self.removed else x.who,
                            sys="" if x.sys in self.removed else x.sys)
            if x.line:
                self.D.note_line(self.ds, key=x.line)
            if x.kind == "scene" and (j + 1 == len(chunk) or chunk[j + 1].scene != x.scene):
                self.D.note_line(self.ds, scene=x.scene)
            out.append(x)
        self.count += len(out)
        return out

    def done(self) -> None:
        self.ds.held = 0


def press_due(s: State) -> bool:
    """16.14 (design 0bbc7af): round s (the state before it) is the last round of a stage that is not the final, and
    the debate goes on: the drama event stage_last_round, before the player chooses."""
    return (s.ch.acts is not None and not s.outcome and not s.in_final() and s.stage_limit > 0
            and s.stage_round + 1 == s.stage_limit)


def rounds_left(s: State) -> int:
    """The rounds left of the debate's limit when round s begins, that round included (16 -> 1)."""
    return s.ch.max_rounds - s.round + 1


def round_start_event(s: State) -> str:
    """The drama event when round s (the state before it) begins, before the player chooses ('' none): the police van
    (design ca69901) when 4 / 1 rounds are left, that round included (rounds_left_4 / rounds_left_1: in any stage,
    the final included); else the last round of a stage that is not the final (stage_last_round, press_due). A round
    that is both plays only the van. Nothing once the debate is over."""
    if s.ch.acts is None or s.outcome:
        return ""
    left = rounds_left(s)
    if left == 4:
        return "rounds_left_4"
    if left == 1:
        return "rounds_left_1"
    return "stage_last_round" if press_due(s) else ""


def press_steps(s: State, memo: Memo) -> list[Step]:
    """The scene of the round-start event when round s begins (round_start_event: method_press / act1_press, van_near /
    van_here, once each), before its choosing screen and after the playback before it (a stage's opening there comes
    first); [] when none is due or no scene plays. The rows of such a scene cannot read the round's context
    (drama.build checks): the scene plays before the round is shown, with the drama state of the playback before it."""
    event = round_start_event(s)
    if not event:
        return []
    from . import drama as D
    dr = D.load()
    if memo.drama is None:
        memo.drama = D.new_state(dr)
    ds = memo.drama
    out: list[Step] = []
    for p in D.play_event(dr, ds, D.Ctx(event), claim_scenes=memo.claim_scenes):
        if p.kind != "scene":
            continue
        rows = [Step(x.who, x.key or x.ident, kind="scene", scene=x.scene, row=x.line, staging=x.staging, args=x.args)
                for x in p.rows]
        for x in rows:
            if x.line:
                D.note_line(ds, key=x.line)
        if rows:
            D.note_line(ds, scene=p.scene)
        out += rows
    return out


def break_ready(s: State) -> bool:
    """The staged screen's break-ready banner (UI_V2_RONPA_READY, §16.7) on the choosing screen of round s (the state
    before it): the final stage, he is off guard this round, no endgame / pending round, the final has a break
    requirement and one more link reaches it."""
    need = s.ch.acts.break_need.get(s.stages_won) if s.staged else None
    return (s.in_final() and s.broken_now() and s.endgame is None and not s.player_locked and need is not None
            and s.links_from(s.ch.acts.final) + 1 >= need)


def advice(s: State) -> tuple[str, tuple]:
    """16.14 (design 1403865): what Arthur says when the player asks him on the choosing screen of round s (the state
    before it): how a topic is won (UI_V2_SEG_GOAL), in the final stage the break requirement (break_line), or
    UI_V2_SEG_BREAK_READY instead while the break-ready banner is up (break_ready; design eb46710). Not a playback
    step and not an engine input."""
    if s.in_final():
        if break_ready(s):
            return "UI_V2_SEG_BREAK_READY", ()
        st = break_line(s)
        return st.sys, st.args
    return "UI_V2_SEG_GOAL", ()


def entry_card_key(card: str) -> str:
    """The label of an entry observation card: ENT<n> -> ENT_D01_<n> (acts_strings.csv)."""
    return f"ENT_D01_{card[3:]}"


def staged_opening(ch, picks, start_events: list, memo: Memo) -> tuple[list[Step], str]:
    """The staged debate's opening (ch 0.3): S07 L001, the entry exchange (its scenes, each pick of hers, the host's
    answer), S07 L004, the first stage's opening (debate_start_events). Returns (steps, entry result). `picks` =
    the observation cards she shows in order (entry.play_answers stops at the result)."""
    from . import drama as D
    from . import entry as E
    dr = D.load()
    memo.drama = ds = D.new_state(dr)
    out = [Step(STAGE, ENTRY_PRE[0])]

    def batch(evs):
        res = []
        for e in evs:
            D.apply_event(dr, ds, e)
            ctx = D.Ctx(e["kind"], card=e.get("card", ""))
            for p in D.play_event(dr, ds, ctx, claim_scenes=memo.claim_scenes):
                res += [Step(x.who, x.key or x.ident, kind="scene", scene=x.scene, row=x.line, staging=x.staging,
                             args=x.args) for x in p.rows] if p.kind == "scene" else []
        return res

    es, ev = E.start(ch)
    out += batch(ev)
    for c in picks:
        if es.result is not None:
            break
        # the card is a third-person note, not her speech (scene writer's review of release 1): a right pick shows
        # nothing of its own (the host's entry_answer_<n> follows at once); a wrong one shows the card's text as the
        # system caption, no speaker, before entry_wrong. The step stays as the pick's marker (args: the card's key)
        es2, ev = E.answer(ch, es, c)
        right = any(e["kind"] == "entry_correct" for e in ev)
        key = entry_card_key(c)
        out.append(Step(kind="pick", sys="" if right else key, args=(("card", key),)))
        es = es2
        out += batch(ev)
    if es.result is None:
        raise ValueError("the entry picks do not finish the entry exchange")
    out.append(Step(sys=OPENING_SYS))
    out += batch(start_events)
    return out, es.result


def script_speakers() -> dict:
    """S07 line -> speaker key (None = a system line) from source/localization/d01/script_d01.csv."""
    import csv
    from . import drama as D
    out = {}
    with open(D.SCRIPT_CSV, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["ID"].startswith("SCR_D01_S07_"):
                out[row["ID"]] = SCRIPT_SPEAKERS.get(row["speaker_zh"], STAGE)
    return out


def staged_outro(outcome: str, memo: Memo) -> list[Step]:
    """After the debate: the S07 lines as today (L012-L015 / L017-L019); a time-limit scene's `line:` continuation
    must be the first of them."""
    lines = outro(outcome)
    if memo.outro_from and memo.outro_from != lines[0]:
        raise ValueError(f"the scene continues with {memo.outro_from}, the outro starts at {lines[0]}")
    spk = script_speakers()
    return [Step(sys=k) if spk.get(k) is None else Step(spk[k], k) for k in lines]


def staged_debate_steps(ch, picks, start_events: list, rounds: list, tells: list, keys: set | None = None,
                        claim_scenes: bool = True) -> dict:
    """The whole staged debate in one list per part: {'entry': 'won'/'lost', 'opening': [Step], 'rounds': [{'press':
    [Step] (the host's line before the stage's last round is chosen, press_steps), 'tell': [(speaker, key)], 'steps':
    [Step]}], 'outro': [Step]}. `rounds` = [(state before, pa, oa)] (as debate_steps),
    `start_events` = debate_start_events of the first state. `claim_scenes` False: no claim-level scene (events
    claim_land / claim_cut / claim_dismantle, kind prefix), as if the index had no such rows; the structural scenes
    (entry, stage openings and ends, noted / refused, recall, endings) still play."""
    from .resolve import resolve_round
    keys = staged_keys() if keys is None else keys
    memo = Memo(claim_scenes=claim_scenes)
    opening, result = staged_opening(ch, picks, start_events, memo)
    out = []
    s2 = None
    for (s, pa, oa), tl in zip(rounds, tells):
        s2, ev = resolve_round(s, pa, oa)
        press = press_steps(s, memo)
        tell = tell_lines(s, tl, memo, keys)
        out.append({"press": press, "tell": tell, "steps": round_steps(s, pa, oa, ev, s2, memo, keys)})
    outro_steps = staged_outro(s2.outcome, memo) if s2 is not None and s2.outcome else []
    return {"entry": result, "opening": opening, "rounds": out, "outro": outro_steps, "memo": memo}
