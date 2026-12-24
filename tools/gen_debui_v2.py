"""The v2 demo D01 debate screen (M2), imported by tools/gen_flows.py: flows/d01_debate_ui.xtflow (the d1debate UI:
the engine's loadout and commands, its outputs on ui#d1debate and ui#cutin, the player's choices, the playback of the
engine's event records), its support tables under data/flow/ (d1ui*) and the game.json entries it adds. See
docs/flows.md §4.12 and docs/ui-contracts.md d1debate; the engine interface is docs/debate-engine-v2.md §2.

Same rules as gen_flows / gen_debui (edge order, no feedback, collections are read back on the next tick): the UI's
own state lives in the maps `u1` (numbers) and `u1S` (strings); the stages run on a beat and are chosen by u1 keys.
The engine's outputs (world.d1*) are latched when a round is shown, so the screen keeps the round while the next
round's values are already on the bus. The UI greys out every choice the engine would not accept (debate-engine-v2
§4: the engine does not validate commands).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import gen_flows as F
from gen_flows import Graph, tref
from gen_debui import add_all, setter, ssel, truth

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ref" / "src"))
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2 import model as M  # noqa: E402
from sherefox_ref.v2.data import load_chapter  # noqa: E402
from sherefox_ref.v2.routes import ROUTES  # noqa: E402
from sherefox_ref.v2 import routes_acts as RA  # noqa: E402

# The variant (setup): "d01" writes flows/d01_debate_ui.xtflow (the unstaged D01 debate, UI d1debate); "d01s" writes
# flows/d01s_debate_ui.xtflow (the staged debate, UI d1sdebate, docs/flows.md §4.16) from the same code: the staged
# behaviour is compiled in only when STAGED, and the graph's engine, table and state names are renamed afterwards
# (rename_graph: d1* -> d1s*, u1* -> us*, d1ui* -> d1sui*), so the d01 output stays as it was.
VARIANT = "d01"
STAGED = False
STEP_KIND = "d1debate"
CH = load_chapter()
UI = "d1debate"
P = f"ui#{UI}"
# The dev shortcut's loadout (ref routes.py route A, ch §12.1); warm-up result pass_clean (M2 brief). The chapter's own
# run uses the loadout the carry step wrote and world.d1Warmup as the chapter left it (tools/gen_inv_v2.py).
DEV = ROUTES["A"].loadout
DEV_WARMUP = "pass_clean"
# Player actions: the d1debate act number -> engine command word (debate-engine-v2 §2.1 d1CmdKind).
ACTS = ["", "argue", "intercept", "dismantle", "stall", "cut", "accept", "last_stand"]
CLAIM_ACTS = (1, 2, 3, 5, 7)
OPP_WORDS = ["attack", "force", "rebut", "parry", "last"]          # tell_a / tell_b 0..4
ISSUE = {"機": "OPP", "法": "METHOD", "動": "MOTIVE"}               # ISSUE_D01_<x>[_SHORT]
SEQ_BASE = 100000   # cut-in sequence numbers start here: v1's debate_ui writes the same ports from 0 up
STAGED_SEQ_BASE = 200000   # the staged screen's (its card / cut_fx sequences too): never equal to the others' values
# Playback dwell after a record (seconds): nothing, a number only, a system line, a spoken line, a cut-in, 論破. Only
# the steps without text use it: a step with a line waits for the player's advance (u1.wt).
DWELL = [0.001, 0.5, 1.8, 2.4, 1.6, 4.0]
DELAY = 0.1      # d1Start / d1Lock -> the engine's outputs are read (written after this flow; queries next tick)
HOLD = 0.6       # after the last record, before the next round is shown
STAGE_TITLE = "CHAP_STG_TITLE"   # the stage showcase's name on the masthead
# the debate's bystanders on the stage: speaker key -> figure id (the centre slot; ui-contracts d1debate stage)
BYSTANDERS = {"SPK_ARTHUR": "arthur", "SPK_INSPECTOR_BASKERVILLE": "baskerville", "SPK_IRENE": "irene",
              "SPK_MARTHA": "martha", "SPK_MRS_HYDE": "mrs_hyde", "SPK_BRIGGS": "briggs"}
CARD_SECS = 1.8
PLAYLIST_MAX = 48   # the scene player's playlist (scenes and operation cards); a longer one would be cut off silently
SC_START = 0.05  # the scene player: start -> its first row (the playlist list reads back first)  # the stage: an act title card (ui#cutin card timeline: in, hold, out) before the row goes on
NOEV = "NOEV"     # staged: the picker's row of the claims without evidence (W1A)
KITCHEN = ("E07", ("06B",))   # ch §12.0 BEAT_D01_REFUTED_1/2: only 06B refuted with the handkerchief
SH, CE, AR = "SPK_SHEREFOX", "SPK_D01_CEDRIC", "SPK_ARTHUR"
MRS, BRI, MAR, IRE, INS = "SPK_MRS_HYDE", "SPK_BRIGGS", "SPK_MARTHA", "SPK_IRENE", "SPK_INSPECTOR_BASKERVILLE"
# Arthur's hint (ref lines.hint, v2 demo E5), by index: 1-4 the action hints (tell code + 1), then the situations; 5
# and 9 every time, the others once per debate (u1 h<index>)
HINTS = ["", "TELL_D01_HINT_ASSERT", "TELL_D01_HINT_PUSH", "TELL_D01_HINT_REBUT", "TELL_D01_HINT_STALL",
         "TELL_D01_HINT_SLIP", "TELL_D01_HINT_KEY", "TELL_D01_HINT_FACT", "TELL_D01_HINT_NOCUT", "TELL_D01_HINT_LAST"]
TELL_WORDS = ["ASSERT", "PUSH", "REBUT", "STALL"]      # his tell lines TELL_D01_<word>_<n> by tell code 0-3
# the tail steps after a round's last record (ref lines.round_steps), in order: 破竹 held, the first psych card, a
# private matter said, cover set and not triggered
TAILS = ["SYS_D01_HACHIKU_KEEP", "SYS_D01_PSYCH_NOTE", "SYS_D01_PRIVATE", "SYS_D01_COVER_WASTED"]
# The playback's extra steps around a record (ref lines.round_steps): (name, before / after the record's main step,
# condition, speaker key or None for a system line, line key). Conditions read only what stays put while the record
# plays (its fields, the lock's claim, the latched round, debate flags changed between records).
EXTRAS = [
    ("xRc", "pre", "k_round && d_crk", AR, "BEAT_D01_REDCRACK_1"),
    ("x09", "pre", "k_round && isC09A", AR, "BEAT_D01_09A_1"),
    ("xL11", "pre", "k_round && modeN == 1 && !L_Dying", None, "SCR_D01_S07_L011"),
    # E8 (design ruling): her cut lands in a normal round: Sherefox's opener right before her claim line (ref
    # lines.cut_open: the keystone's _3 once per debate, else _1 / _2 in turn)
    ("xCo", "pre", "k_round && modeN == 0 && coLand", SH, "@coKey"),
    ("xIre", "pre", "k_pAttach && isF09A", IRE, "REACT_D01_09A_3"),
    ("xCl1", "pre", "clashRec && !d_clsh", CE, "BEAT_D01_CLASH_1"),
    ("xCl2", "pre", "clashRec && !d_clsh", SH, "BEAT_D01_CLASH_2"),
    ("xLcS", "pre", "lcRec", CE, "@lcStateK"),
    # E7 (ch §7): her claim contradicts her record (red crack): his catch and her hard sell, before SYS_D01_REDCRACK
    ("xExC", "pre", "k_pDmg && c_contradiction && exHas", CE, "@exCatchK"),
    ("xExS", "pre", "k_pDmg && c_contradiction && exHas", SH, "@exSellK"),
    # E7: the Break by chain length and issues (not a keystone Break), the Reverse Break: the conditions first
    ("xCRd", "pre", "k_ronpa && viaChain", None, "SYS_D01_CHAIN_READY"),
    ("xRRd", "pre", "k_reverseRonpa", None, "SYS_D01_REV_READY"),
    ("xLc4", "pre", "lcRec && lcP05 && L_Cracks >= 1", CE, "BEAT_D01_LASTCARD_4"),
    ("xLc2", "pre", "lcRec && lcP05 && L_Cracks >= 1", INS, "BEAT_D01_LASTCARD_2"),
    ("xLc3", "pre", "lcRec && lcP05 && L_Cracks == 0", INS, "BEAT_D01_LASTCARD_3"),
    ("xL7", "pre", "k_over && rsSurr", None, "SCR_D01_S07_L007"),
    ("xL8", "pre", "k_over && rsSurr", CE, "SCR_D01_S07_L008"),
    ("x6B", "post", "k_round && isC06B && carE07", AR, "BEAT_D01_SOPH_06B_1"),
    ("x6C", "post", "k_round && isC06C", AR, "BEAT_D01_SOPH_06C_1"),
    ("x3C", "post", "k_round && apSoph && !(isC06B && carE07) && !isC06C", AR, "BEAT_D01_SOPH_03C_1"),
    ("xP1", "post", "k_round && d_p1f", "", "BEAT_D01_P1A_1"),
    ("xMrs", "post", "k_pAttach && isF09A", MRS, "REACT_D01_09A_2"),
    ("xP1b", "post", "k_pAttach && d_p1f", AR, "BEAT_D01_P1A_2"),
    ("x2C", "post", "k_pAttach && isF02C", MRS, "BEAT_D01_02C_1"),
    ("x7a", "post", "(k_pAttach && isF07A) || (k_oDmg && c_intercept && isC07A)", MAR, "BEAT_D01_07A_1"),
    ("x7b", "post", "(k_pAttach && isF07A) || (k_oDmg && c_intercept && isC07A)", BRI, "BEAT_D01_07A_2"),
    # E5: a sophistry link landed (not a psych card: no crack), after the link's other lines
    ("xCrk", "post", "k_pAttach && myClaimSoph && !scPsych", None, "SYS_D01_CRACK"),
    # E7 (design 4ac5faf): her chain long enough for a Break but he is not in 破防 at the round's end (once per debate)
    ("xNb", "post", "k_pAttach && nbNow && !d_nb", None, "SYS_D01_CHAIN_NOBREAK"),
    # E5: the first time 破竹 goes up in the debate (after SHF_HACHIKU_n); he enters 困獸
    ("xHkA", "post", "k_hachiku && n2 > n1 && !d_hkA", AR, "STATE_D01_ART_HACHIKU"),
    ("xCor", "post", "k_crossed && xP", AR, "STATE_D01_ART_CORNERED"),
    ("xRf1", "post", "k_refuted && rfKit", BRI, "BEAT_D01_REFUTED_1"),
    ("xRf2", "post", "k_refuted && rfKit", MAR, "BEAT_D01_REFUTED_2"),
    ("xRf3", "post", "k_refuted && rfHas", SH, "BEAT_D01_REFUTED_3"),
    ("xRf4", "post", "k_refuted && rfHas", AR, "BEAT_D01_REFUTED_4"),
    ("xBr1", "post", "k_shisshu && n1 == 1", SH, "STATE_D01_SHF_BREACHED"),
    ("xBr2", "post", "k_shisshu && n1 == 1", AR, "STATE_D01_ART_BREACHED"),
    ("xLc5", "post", "lcEnd", SH, "BEAT_D01_LASTCARD_5"),
    ("xLc6", "post", "lcEnd && !outOver", AR, "BEAT_D01_LASTCARD_6"),
    ("xL9", "post", "k_endgame && dyNow && !outOver", None, "SCR_D01_S07_L009"),
    ("xL16", "post", "k_over && rsLimit && !ovWin", None, "SCR_D01_S07_L016"),
]


# ---------------------------------------------------------------------------------------------- tables


def WN(expr: str) -> str:
    """The staged screen's whole number: rounded half up, never below 0 (its gauges and system lines)."""
    return f"max(0, round({expr}))"


def R2(expr: str) -> str:
    """An expression rounded to two decimals (the chapter's §12 tables: 103.49, 82.8, 43.31)."""
    return f"round(({expr}) * 100) / 100"

def ev_key(e: str) -> str:
    return f"C_D01_{e}_NAME" if CH.evidence[e].psych_card else f"E_D01_{e[1:]}_NAME"


def person(cid: str) -> str:
    """The speaker key of the person whose regard a private-matter claim costs (SYS_D01_PRIVATE {person}), "" for none."""
    c = CH.claims[cid]
    if not c.private:
        return ""
    if cid not in CH.private_favour:
        raise SystemExit(f"claim {cid} is a private matter with no person (d01_extra.json private_favour)")
    return f"SPK_{CH.private_favour[cid][0].upper()}"


def tables() -> dict[str, list[dict]]:
    claims = []
    for cid, c in CH.claims.items():
        # appr: the appraisal the claim contradicts (BEAT_D01_SOPH_03C_1, ref lines), "" for none
        appr = next((k for k in c.conflicts if k in CH.appraisals), "")
        # staged: a claim without evidence (W1A) is in the picker's no-evidence row (NOEV)
        claims.append({"id": cid, "evidence": c.evidence or NOEV, "label": f"CLM_D01_{cid}",
                       "line": f"CLM_D01_{cid}_LINE",
                       "short": f"CLM_D01_{cid}_SHORT",
                       "appr": appr,
                       "issue": f"ISSUE_D01_{ISSUE[c.issue]}_SHORT", "issueName": f"ISSUE_D01_{ISSUE[c.issue]}",
                       "catch": 0, "psych": int(c.psych_card), "private": int(c.private),
                       "person": person(cid), "react": f"REACT_D01_ISSUE_{ISSUE[c.issue]}"})
    for cid, cd in CH.cards.items():
        if cd.kind == "unfav":
            claims.append({"id": f"{M.CATCH}:{cid}", "evidence": M.CATCH, "label": "UI_V2_SEIZE", "appr": "",
                           # E7 (design ruling): chains and the public record show the caught U card's short label;
                           # UI_V2_SEIZE stays the row's name in the claim picker
                           "short": f"CARD_D01_{cid}_SHORT",
                           "line": f"CARD_D01_{cid}_CATCH", "issue": f"ISSUE_D01_{ISSUE[cd.issue]}_SHORT",
                           "issueName": f"ISSUE_D01_{ISSUE[cd.issue]}", "catch": 1, "psych": 0, "private": 0,
                           "person": "",
                           "react": f"REACT_D01_ISSUE_{ISSUE[cd.issue]}"})
    keys = F.string_keys()

    def have(k: str, alt: str) -> str:
        return k if k in keys else alt
    cards = []
    for cid, cd in CH.cards.items():
        # a line the package does not have falls back: 強辯 / 改口 -> 立論; knocked down -> his generic reaction to a
        # fact / a lie knocked down (facts have no _DOWN: only sophistry knocks them down)
        state = f"CARD_D01_{cid}_STATE"
        down = have(f"CARD_D01_{cid}_DOWN", "REACT_D01_FACT_SOPH_1" if cd.is_fact else "REACT_D01_LIE_SOPH")
        # lie / fav (E5 hints): a lie (NOCUT), a favourable fact (FACT; a slip's unfavourable fact is not one)
        if cid.endswith("'"):     # staged: a retraction card X' speaks its data's retract.loc (drama.retract_loc)
            from sherefox_ref.v2 import drama as D
            loc = D.retract_loc(cid)
            cards.append({"id": cid, "kind": cd.kind, "fact": int(cd.is_fact), "key": int(cd.keystone),
                          "lie": int(cd.is_lie), "fav": int(cd.is_fact and cd.kind != "unfav"),
                          "label": loc["label"], "short": have(loc["label"] + "_SHORT", loc["label"]),
                          "issue": f"ISSUE_D01_{ISSUE[cd.issue]}_SHORT" if cd.issue else "",
                          "issueName": f"ISSUE_D01_{ISSUE[cd.issue]}" if cd.issue else "",
                          "state": loc["state"], "push": have(loc["push"], loc["state"]), "retract": loc["state"],
                          "down": have(loc["down"], "REACT_D01_LIE_SOPH"), "tell": ""})
            continue
        cards.append({"id": cid, "kind": cd.kind, "fact": int(cd.is_fact), "key": int(cd.keystone),
                      "lie": int(cd.is_lie), "fav": int(cd.is_fact and cd.kind != "unfav"),
                      "label": f"CARD_D01_{cid}", "short": f"CARD_D01_{cid}_SHORT",
                      "issue": f"ISSUE_D01_{ISSUE[cd.issue]}_SHORT" if cd.issue else "",
                      "issueName": f"ISSUE_D01_{ISSUE[cd.issue]}" if cd.issue else "",
                      # E8: the card ref model.never_in_hand names is never said as 強辯: its _PUSH line cannot show
                      "state": state,
                      "push": state if cid == M.never_in_hand(CH) else have(f"CARD_D01_{cid}_PUSH", state),
                      "retract": have(f"CARD_D01_{cid}_RETRACT", state), "down": down,
                      "tell": f"CARD_D01_{cid}_TELL" if cd.kind == "unfav" else ""})
    ev = [{"id": e, "name": ev_key(e)} for e in CH.evidence] + [{"id": M.CATCH, "name": "UI_V2_SEIZE"}]
    if STAGED:
        ev.append({"id": NOEV, "name": "UI_V2_SEG_NO_EVIDENCE"})
    # spoken lines that replace the default one: CUT_D01_<claim>_<card> (his reaction to that cut, replaces _DOWN),
    # LINK_D01_<a>_<b> (承接, replaces the claim line) and REACT_D01_<claim>[_1] (his own reaction to that claim
    # landing, replaces the reaction by issue); only keys the string tables have
    lines = []
    for k in sorted(keys):
        parts = k.split("_")
        if k.startswith("CUT_D01_") and len(parts) == 4:
            lines.append({"id": f"CUT:{parts[2]}:{parts[3]}", "key": k})
        elif k.startswith("LINK_D01_") and len(parts) == 4:
            lines.append({"id": f"LINK:{parts[2]}:{parts[3]}", "key": k})
            # E7: a pair ch §8 marks ↔ has one line for both orders (ref lines.link_key)
            a, b = parts[2], parts[3]
            if (b, a) in CH.continuations and (a, b) in CH.continuations and f"LINK_D01_{b}_{a}" not in keys:
                lines.append({"id": f"LINK:{b}:{a}", "key": k})
        elif k.startswith("REACT_D01_") and parts[2] in CH.claims and (len(parts) == 3 or parts[3] == "1"):
            lines.append({"id": f"REACT:{parts[2]}", "key": k})
    # v2 demo 4.3 (ref sherefox_ref.v2.lines): the claims that break a card (`<card>:<claim>`, Arthur's NOCUT hint)
    # and the refute lines with a picked-up evidence item (BEAT_D01_REFUTED_*: its name, the hotspot where it lies,
    # the handkerchief's beat for 06B only)
    brk = [{"id": f"{card}:{cl}"} for card in CH.cards for cl in sorted(CH.breakers.get(card, ()))]
    spots = json.loads((ROOT / "data" / "d01" / "d1Hotspot.json").read_text(encoding="utf-8"))
    refute = []
    for cid, c in CH.claims.items():
        for via, line in c.opp_refute:
            if via not in CH.evidence:
                continue
            hs = next(x["id"] for x in spots if via in x["ev"].split(","))
            refute.append({"id": line, "item": ev_key(via), "place": f"HS_D01_{hs[2:]}_NAME",
                           "kitchen": int(via == KITCHEN[0] and cid in KITCHEN[1])})
    # E7 (ch §7 互斥表): per claim, the claims of her record it contradicts and his catch / her hard sell for each
    # (ref lines.excl_keys); the playback takes the earliest record entry (u1Used)
    excl = []
    for cid, c in CH.claims.items():
        if not c.exclusive:
            continue
        if len(c.exclusive) > xn():
            raise SystemExit(f"claim {cid}: more exclusive claims than d1uiExcl has columns")
        row = {"id": cid}
        for i in range(1, xn() + 1):
            o = c.exclusive[i - 1] if i <= len(c.exclusive) else ""
            ck, sk = LN.excl_keys(cid, o) if o else ("", "")
            if o and not {ck, sk} <= keys:
                raise SystemExit(f"claims {cid} / {o}: no {ck} / {sk} in the strings (ch §7)")
            row.update({f"x{i}": o, f"catch{i}": ck, f"sell{i}": sk})
        excl.append(row)
    # E8: the scripted 承接 pairs (ch §8; the damage preview's 延續加成, ref preview.py), `<a>:<b>` = b follows a
    cont = [{"id": f"{a}:{b}"} for a, b in sorted(CH.continuations)]
    return {"d1uiClaim": claims, "d1uiCard": cards, "d1uiEv": ev, "d1uiLine": lines, "d1uiBreak": brk,
            "d1uiRefute": refute, "d1uiExcl": excl, "d1uiCont": cont}


SIGNALS = {
    "bgmD1": {"type": "string", "initial": ""},    # d01_debate_ui -> music: the debate's music moment (4.3)
    "d1Cue": {"type": "string", "initial": ""},    # d01_debate_ui -> dialogue: S07's lines after it (postWin / postLose)
    # the stage's scene player (docs/flows.md §4.12 stage): world.d1Scene (a d1Stage scene id or a comma list) is
    # played on world.d1ScenePlay; world.d1SceneDone when its last row is done. The showcase step (d1show) plays its
    # steps.arg the same way.
    "d1Scene": {"type": "string", "initial": ""},
    "d1ScenePlay": {"type": "pulse"},
    "d1SceneDone": {"type": "pulse"},
    "d1ShowEnd": {"type": "pulse"},     # the showcase's scenes are done: main goes back to the title
}
COLLECTIONS = {
    "u1": {"kind": "map", "type": "number", "capacity": 112},
    "u1S": {"kind": "map", "type": "string", "capacity": 32},
    "u1Pl": {"kind": "list", "type": "string", "capacity": PLAYLIST_MAX},   # the stage: the scene playlist
    "u1F": {"kind": "list", "type": "string", "capacity": 16},          # the record being played, split at |
    "u1N": {"kind": "list", "type": "number", "capacity": 16},
    "u1G": {"kind": "list", "type": "string", "capacity": 16},          # the next record (lookahead), split at |
    "u1GN": {"kind": "list", "type": "number", "capacity": 16},
    "u1Ev": {"kind": "list", "type": "string", "capacity": 24, "unique": True},   # evidence with claims
    "u1EvSel": {"kind": "map", "type": "bool", "capacity": 24},
    "u1Cl": {"kind": "list", "type": "string", "capacity": 16},         # claims of the chosen evidence
    "u1ClOk": {"kind": "map", "type": "number", "capacity": 40},
    "u1ClSel": {"kind": "map", "type": "bool", "capacity": 16},
    "u1ClKind": {"kind": "map", "type": "string", "capacity": 16},
    "u1ClCrk": {"kind": "map", "type": "string", "capacity": 16},
    "u1ClStd": {"kind": "map", "type": "string", "capacity": 16},
    "u1ClXtr": {"kind": "map", "type": "string", "capacity": 16},
    "u1ClNote": {"kind": "map", "type": "string", "capacity": 16},     # E8: restated / void tag
    "u1OSel": {"kind": "map", "type": "bool", "capacity": 16},
    "u1PCr": {"kind": "map", "type": "number", "capacity": 16},
    "u1Iss": {"kind": "map", "type": "number", "capacity": 4},
    "u1LkIss": {"kind": "map", "type": "number", "capacity": 4},     # issues of the claims that can still be linked
    "u1Rec": {"kind": "list", "type": "string", "capacity": 32},
    "u1RecId": {"kind": "map", "type": "string", "capacity": 32},
    "u1RecN": {"kind": "map", "type": "number", "capacity": 32},
    "u1RecNT": {"kind": "map", "type": "string", "capacity": 32},     # the round of a record row, as text
    "u1RecL": {"kind": "map", "type": "string", "capacity": 32},
    "u1RecU": {"kind": "map", "type": "string", "capacity": 32},
    "u1RecS": {"kind": "map", "type": "string", "capacity": 32},
    "u1RecC": {"kind": "map", "type": "string", "capacity": 32},
    "u1RecSt": {"kind": "map", "type": "string", "capacity": 32},
    "u1Used": {"kind": "map", "type": "number", "capacity": 40},       # E7: claim -> its first public record row
    "u1Pv": {"kind": "map", "type": "bool", "capacity": 8},          # E5: private-matter claims announced
    "u1None": {"kind": "list", "type": "string", "capacity": 1},     # E6: never filled (the lists before round 1)
}


# ---------------------------------------------------------------------------------------------- the staged variant
# docs/flows.md §4.16: flows/d01s_debate_ui.xtflow drives UI d1sdebate from the staged engine d01s (docs/debate-engine-
# v2.md §10). It shares nothing with the unstaged screen but ui#cutin (its sequence numbers from STAGED_SEQ_BASE on).

D01_DEFAULTS = {}
STAGED_UI = "d1sdebate"
STAGED_STEP_KIND = "d1sdebate"         # tools/build_data.py VERSIONS_STAGED_KIND (chapter 103)
STAGED_DEV = RA.ROUTES["1"].loadout     # the fixed loadout (routes_acts FULL, A01 + A04, every note: route 1's)
STAGED_WARMUP = "pass"                  # the staged data has no warm-up (debate-engine-v2 §10.2)
STAGED_STATE_PREFIX = "us"              # u1* -> us*
# The staged screen's own signals: 回到標題 on the result overlay (main goes back to the title, gen_flows)
STAGED_SIGNALS = {"d1sBack": {"type": "pulse"},
                  "bgmD1s": {"type": "string", "initial": ""}}     # the music moment (as bgmD1 for d01_debate_ui)
# Its own collections besides the renamed u1*: the drama state (docs/debate-drama-v2.md §2: dStg, dRsn, dEnt, dSw,
# dNote, dRnd, dHeld, dScR, dP<n>, dF<i>), the picker's bag group and its flags
STAGED_COLLECTIONS = {
    "usD": {"kind": "map", "type": "number", "capacity": 96},
    "usEvT": {"kind": "list", "type": "string", "capacity": 24, "unique": True},   # evidence on the table (picker)
    "usEvB": {"kind": "list", "type": "string", "capacity": 24, "unique": True},   # evidence in the bag (picker)
    "usEvX": {"kind": "map", "type": "bool", "capacity": 24},     # ev_table exhibit
    "usEvSrc": {"kind": "map", "type": "number", "capacity": 24},  # ev_bag src (1 noted / 2 blocked)
    # the round's records split at | into one list (filled when the playback starts): the claim event looked ahead
    # at the round record (docs/debate-drama-v2.md §5.1: the scene plays where she says the claim)
    "usZ": {"kind": "list", "type": "string", "capacity": 320},
}


def setup(variant: str) -> None:
    """Select the variant's module globals (the d01 values are the module's defaults)."""
    global VARIANT, STAGED, STEP_KIND, CH, UI, P, DEV, DEV_WARMUP, SEQ_BASE
    if not D01_DEFAULTS:
        D01_DEFAULTS.update(CH=CH, UI=UI, DEV=DEV, DEV_WARMUP=DEV_WARMUP, SEQ_BASE=SEQ_BASE)
    VARIANT = variant
    STAGED = variant == "d01s"
    if STAGED:
        CH, UI, DEV, DEV_WARMUP, SEQ_BASE = (load_chapter("d01s"), STAGED_UI, STAGED_DEV, STAGED_WARMUP,
                                             STAGED_SEQ_BASE)
        STEP_KIND = STAGED_STEP_KIND
    else:
        d = D01_DEFAULTS
        CH, UI, DEV, DEV_WARMUP, SEQ_BASE = d["CH"], d["UI"], d["DEV"], d["DEV_WARMUP"], d["SEQ_BASE"]
        STEP_KIND = "d1debate"
    P = f"ui#{UI}"


def engine_names() -> dict[str, str]:
    """The d01 engine's signal, collection and table names -> the staged engine's (gen_debate_v2 setup)."""
    import gen_debate_v2 as GD
    cur = GD.VARIANT
    GD.setup("d01")
    a = (dict(GD.SIGNALS), dict(GD.COLLECTIONS), dict(GD.TABLES))
    GD.setup("d01s")
    b = (dict(GD.SIGNALS), dict(GD.COLLECTIONS), dict(GD.TABLES))
    GD.setup(cur) if cur else None
    out = {}
    for da, db in zip(a, b):
        for n in da:
            m = "d1s" + n[2:]
            if m not in db:
                raise SystemExit(f"the staged engine has no {m} (for {n})")
            out[n] = m
    return out


_RENAME: dict[str, str] = {}


def rename_map() -> dict[str, str]:
    """Every name the staged variant renames: the engine's (d1* -> d1s*), the screen's state (u1* -> us*) and its
    aux tables (d1ui* -> d1sui*)."""
    if not _RENAME:
        _RENAME.update(engine_names())
        for n in COLLECTIONS:
            _RENAME[n] = STAGED_STATE_PREFIX + n[2:]
        for n in D01_TABLE_NAMES:
            _RENAME[n] = "d1sui" + n[4:]
    return _RENAME


D01_TABLE_NAMES = ("d1uiClaim", "d1uiCard", "d1uiEv", "d1uiLine", "d1uiBreak", "d1uiRefute", "d1uiExcl", "d1uiCont")


def _rn(v: str, m: dict) -> str:
    if v in m:
        return m[v]
    for pre in ("world.", "map:", "coll:", "table:"):
        if v.startswith(pre):
            rest = v[len(pre):]
            head = rest
            for sep in (".", "["):
                head = head.split(sep, 1)[0]
            if head in m:
                return pre + m[head] + rest[len(head):]
    if v.startswith("ui#d1debate.") or v.startswith("ui.d1debate."):
        raise SystemExit(f"rename: the staged graph names the unstaged UI ({v})")
    return v


def rename_graph(g: Graph) -> Graph:
    """The staged graph: every engine / state / aux table name of the d01 code renamed (rename_map), in node params
    (atrium.ui.list fields included) and edge ends."""
    m = rename_map()
    for nd in g.nodes + g.late:
        prm = nd.get("params", {})
        for k, v in list(prm.items()):
            if k == "fields" and isinstance(v, str):
                prm[k] = json.dumps({f: _rn(x, m) for f, x in json.loads(v).items()}, ensure_ascii=False)
            elif isinstance(v, str):
                prm[k] = _rn(v, m)
    for e in g.edges:
        e["from"] = _rn(e["from"], m)
        e["to"] = _rn(e["to"], m)
    return g


def staged_decl() -> tuple[dict, dict]:
    """The staged screen's signals and collections (gen_flows game.json)."""
    m = rename_map()
    colls = {m[n]: dict(v) for n, v in COLLECTIONS.items()}
    clash = set(colls) & set(STAGED_COLLECTIONS)
    if clash:
        raise SystemExit(f"staged collections declared twice: {sorted(clash)}")
    colls.update(STAGED_COLLECTIONS)
    return dict(STAGED_SIGNALS), colls


def staged_tables() -> dict[str, list[dict]]:
    """The staged screen's aux tables (d1sui*): tables() on the staged chapter, every shown key through
    tools/d1s_strings.py staged_key (a staged override D1S_<id> where acts_strings.csv has its own text)."""
    import d1s_strings as DS
    m = rename_map()
    cur = VARIANT
    setup("d01s")
    try:
        t = tables()
    finally:
        setup(cur)
    keys = F.string_keys()
    out = {}
    for name, rows in t.items():
        conv = []
        for r in rows:
            conv.append({k: (DS.staged_key(v) if isinstance(v, str) and DS.staged_key(v) != v and DS.staged_key(v) in keys
                             else v) for k, v in r.items()})
        out[m[name]] = conv
    out["d1suiSwap"] = staged_aux_swaps()
    out["d1suiRepl"] = staged_aux_repl()
    return out


def gen_d01sui() -> Graph:
    """flows/d01s_debate_ui.xtflow (docs/flows.md §4.16)."""
    cur = VARIANT
    setup("d01s")
    try:
        g = gen_d01ui()
    finally:
        setup(cur)
    return rename_graph(g)


# ---------------------------------------------------------------------------------------------- the flow

def issues_text(g: Graph, T, pfx: str, coll: str, table: str, kmax: int = 12) -> str:
    """E7: {issues} of SYS_D01_CHAIN_READY / REV_READY: the issue names a chain (list `coll`, ids of `table`) covers,
    in the order the chain first reaches them, joined by UI_TAG_SEP (ref lines.chain_issues)."""
    xs = list(ISSUE.values())
    for k in range(kmax):
        item = g.cget(f"{pfx}i{k}", coll, g.k(k))
        g.tget(f"{pfx}n{k}", table, "issueName", g.tfind(f"{pfx}r{k}", table, "id", item))
        for x in xs:
            g.n(f"{pfx}h{k}{x}", g.cmp(f"{pfx}c{k}{x}", f"{pfx}n{k}", g.k(f"ISSUE_D01_{x}")))
    for x in xs:
        expr = "99"
        for k in range(kmax - 1, -1, -1):
            expr = f"{pfx}h{k}{x} ? {k} : ({expr})"
        g.x(f"{pfx}f{x}", expr)          # the first chain position with issue x (99: none)
    for x in xs:
        g.x(f"{pfx}k{x}", " + ".join(f"({pfx}f{y} < {pfx}f{x} ? 1 : 0)" for y in xs if y != x))
    g.x(f"{pfx}cnt", " + ".join(f"({pfx}f{x} < 99 ? 1 : 0)" for x in xs))
    names = []
    for pos in range(3):
        key = ssel(g, f"{pfx}p{pos}", [(T(f"{pfx}p{pos}{x}", f"{pfx}f{x} < 99 && {pfx}k{x} == {pos}"),
                                        g.k(f"ISSUE_D01_{x}")) for x in xs], g.k(""))
        names.append(g.text(f"{pfx}t{pos}", key))
    sep = g.text(f"{pfx}sep", g.k("UI_TAG_SEP"))
    s1 = g.sel(f"{pfx}s1", T(f"{pfx}s1c", f"{pfx}cnt >= 2"), sep, g.k(""))
    s2 = g.sel(f"{pfx}s2", T(f"{pfx}s2c", f"{pfx}cnt >= 3"), sep, g.k(""))
    return g.fmt(f"{pfx}j2", "{a}{b}", g.fmt(f"{pfx}j1", "{a}{b}{c}{d}", names[0], s1, names[1], s2), names[2])


def gen_d01ui() -> Graph:
    steps = json.loads((ROOT / "data" / "steps.json").read_text(encoding="utf-8"))
    for st in steps:
        if st["kind"] == "d1show" and len(st["arg"].split(",")) > PLAYLIST_MAX:
            raise SystemExit(f"steps.json {st['id']}: the showcase's playlist has more than {PLAYLIST_MAX} entries")
    g = Graph()
    T = truth(g)
    langEn = g.put("langEn", g.cmp("langEnC", "world.language", g.k("en")))
    setn, sets = setter(g, "u1"), setter(g, "u1S")
    g.text("oppName", g.k("SPK_D01_CEDRIC"))

    # ---- UI state
    for k in ("ph", "act", "armed", "stAt", "rsAt", "lockAt", "r2", "ref", "pb", "pbAt", "ev", "hpM", "hpO", "pat",
              "endAt", "soph", "intBlk", "rmN", "patD", "tail", "sub", "intro", "crk", "p1f", "p1u", "clsh", "clsP",
              "cutOk", "m8", "m9", "m10", "hush", "hkA", "hkP", "shk", "shkP", "psn", "gsv", "nb", "nbP", "co", "coK",
              "sc", "sr", "sci", "sFrom", "sNx", "sShow", "sAt", "sGo", "wt", "sOp", "sOr") + staged_keys_of()[0]:
        g.mget("d_" + k, "u1", g.k(k))
    for k in ("ev", "claim", "target", "hintK", "hintW", "hint2K", "hint2W", "cen") + staged_keys_of()[1]:
        g.mget("s_" + k, "u1S", g.k(k))
    g.n("hasClaimN", g.cmp("hasClaimC", "s_claim", g.k(""), "ne"))
    g.n("hasTgtN", g.cmp("hasTgtC", "s_target", g.k(""), "ne"))
    g.n("hasEvN", g.cmp("hasEvC", "s_ev", g.k(""), "ne"))

    # ---- the beat (every tick) and the stages (u1 flags / times; a stage clears its own key)
    g.node("clock", "clock")
    g.put("now", "clock.seconds")
    g.node("beat", "filter", op="deadband", threshold=0)
    g.edge("clock.seconds", "beat.in")
    g.n("settingsOnN", "world.settingsShown")
    beat = g.when("beatOn", "beat.passed", T("beatOk", "!settingsOnN"))

    def stage(name: str, cond: str, clear: str | None = None) -> str:
        p = g.when(name, beat, T(name + "Go", cond))
        if clear:
            setn(p, clear, g.k(0))
        return p

    stT = stage("stG", "d_stAt > 0 && now >= d_stAt", "stAt")
    rsT = stage("rsG", "d_rsAt > 0 && now >= d_rsAt", "rsAt")
    r2T = stage("r2G", "d_r2 > 0", "r2")
    refT = stage("refG", "d_ref > 0", "ref")
    lockT = stage("lockG2", "d_lockAt > 0 && now >= d_lockAt", "lockAt")
    g.x("soon", f"now + {DELAY}")

    # ---- start: the d1debate step begins; the carry step wrote the loadout, or (the title's dev shortcut, world.d1Dev)
    # route A's fixed set is written now. S07 L001-L003 play on the vn (dialogue, `pre`); the debate itself starts with
    # world.debGo (v2 demo 4.3): reset, then d1Start a few ticks later (it reads the loadout)
    g.cmp("isDebK", "world.stepKind", g.k(STEP_KIND))
    g.n("isDebKN", "isDebK")
    begin = g.when("begin", "world.stepBegin", "isDebK")
    dev = g.when("devM", begin, "world.d1Dev")
    # staged (§4.16): no S07 lines on the vn first: the debate starts when the step begins
    start = begin if STAGED else g.when("start", "world.debGo", "isDebK")
    # v2 demo E6 (V2): the UI state is cleared when the step begins too (the music moment of the debate before, u1
    # m8 / m9 / m10 / hush, must not reach this step's first ticks), and again on world.debGo
    for sfx, pulse in ((("", start),) if STAGED else (("", start), ("B", begin))):
        for coll in ("u1", "u1S", "u1RecId", "u1RecN", "u1RecNT", "u1RecL", "u1RecU", "u1RecS", "u1RecC", "u1RecSt",
                     "u1Pv", "u1Used") + (("usD", "usEvX", "usEvSrc") if STAGED else ()):
            g.edge(pulse, g.eff(f"clr{sfx}_{coll}", "atrium.map.clear", coll))
        for coll in ("u1F", "u1N", "u1G", "u1GN", "u1Rec") + (("usEvB", "usZ") if STAGED else ()):
            g.edge(pulse, g.eff(f"sClr{sfx}_{coll}", "atrium.coll.clear", coll))
    # v2 demo E6 (V1): the screen is shown on world.debGo, but the engine's round 1 is latched only after the opening
    # step (S07 L004). Until then every port shows the new debate's initial state: `fresh` states, on when the step
    # begins and on debGo, off on the pulse that writes the real value (the round shown, a playback step, a float)
    g.merge("frOnP", begin) if STAGED else g.merge("frOnP", begin, start)

    def fresh(name: str, off: str) -> str:
        return fresh_state(g, name, off)
    for coll, items in (("d1Carry", DEV.carried), ("d1Appraised", DEV.appraisals), ("d1Notes", DEV.notes)):
        g.edge(dev, g.eff(f"clr_{coll}", "atrium.coll.clear", coll))
        g.edge(dev, add_all(g, f"add_{coll}", coll, g.k(",".join(items))))
    # the debate-only row has no investigation, so no private view (d1PrivNote: the investigation's, not renamed; the
    # whole chapter keeps the player's, which the picker preselects as in chapter 101)
    g.edge(dev, g.eff("clr_d1PrivNote", "atrium.map.clear", "d1PrivNote"))
    g.x("stSoon", "now + 0.1")
    setn(start, "stAt", "stSoon")
    # E6 (V1): from debGo on the screen is busy (the opening plays next), at full credibility on both sides
    setn(start, "ph", g.k(2))
    for pulse in ((begin,) if STAGED else (begin, start)):
        setn(pulse, "hpM", g.k(CH.player_max_hp))
        setn(pulse, "hpO", g.k(CH.opp_max_hp))
    g.edge(g.latch("wuDev", g.k(DEV_WARMUP), dev), "world.d1Warmup")
    # the debate's seed (debate-engine-v2 §3.4): the next value of the simulation's rng when the step begins, so a
    # replay draws the same seed and two debates in one run differ; the engine reads it at d1Start
    g.node("seedRng", "atrium.rng")
    g.edge(start, "seedRng.trigger")
    g.put("seedU", "seedRng.value")
    g.edge(g.x("seedV", "floor(seedU * 16777216)"), "world.d1Seed")
    if STAGED:
        staged_start(g, T, setn, sets, stT)
    else:
        g.edge(stT, "world.d1Start")
        # the opening (S07 L004) plays as one playback step before round 1 is shown (the record lists are empty; ev
        # past the end, so the playback ends after it and shows the round)
        for k, v in (("intro", 1), ("ph", 2), ("pb", 2), ("sub", 0), ("ev", 999)):
            setn(stT, k, g.k(v))

    # ---- the stage's scene player (docs/flows.md §4.12 stage; d1Stage, docs/data-schema.md §3.2): plays the rows of
    # the scenes of a playlist on the stage, one row a click; a card row shows the act title card (ui#cutin) and waits
    # CARD_SECS (its line, if any, after it; a row without a line goes on by itself). u1 sc = playing, sr = the row
    # shown, sci = the playlist index, sFrom = the row to search the scene from, sNx = fetch the next row on the next
    # beat, sShow = the row was just chosen (its one-shots on the next beat, when its values read back), sAt = the
    # card's end. The showcase step (d1show) plays its steps.arg; world.d1ScenePlay plays world.d1Scene.
    if not STAGED:
        sw, scShow, scLineP, scCardLine = showcase_player(g, T, setn, sets, stage)
    else:
        sw = scShow = scLineP = scCardLine = None     # the drama's scene player (staged_player), after the records

    # ---- a round is shown: latch the engine, reset the choice, rebuild the lists on the next beat
    return gen_rounds(g, T, setn, sets, stage, langEn, start, begin, rsT, r2T, refT, lockT, stT, sw, scShow,
                      scLineP, scCardLine)


def showcase_player(g: Graph, T, setn, sets, stage):
    """The d1Stage scene player and the showcase's operation cards (unstaged screen only)."""
    g.cmp("isShowK", "world.stepKind", g.k("d1show"))
    showB = g.when("showB", "world.stepBegin", "isShowK")
    g.edge(showB, g.eff("clrSh_u1", "atrium.map.clear", "u1"))
    g.edge(showB, g.eff("clrSh_u1S", "atrium.map.clear", "u1S"))
    scGo = g.merge("scGo", showB, "world.d1ScenePlay")
    g.edge(scGo, g.eff("plClr", "atrium.coll.clear", "u1Pl"))
    g.edge(scGo, add_all(g, "plAdd", "u1Pl", g.sel("plSrc", "isShowK", "world.stepArg", "world.d1Scene")))
    for k, v in (("sc", 1), ("sci", 0), ("sFrom", 0), ("sNx", 0), ("sShow", 0), ("sAt", 0), ("sr", -1)):
        setn(scGo, k, g.k(v))
    # the playlist's own queries (its count, its entries) read the new list only a tick or two later: the first row
    # is fetched SC_START seconds after the start
    setn(scGo, "sGo", g.x("scGoAt", f"now + {SC_START}"))
    setn(stage("scStartG", "d_sc == 1 && d_sGo > 0 && now >= d_sGo", "sGo"), "sNx", g.k(1))
    setn(showB, "ph", g.k(2))     # the showcase: the screen is busy (phase 1: the stage, a click goes on)
    g.count("plN", "u1Pl")
    g.cget("plCur", "u1Pl", g.p("d_sci"))
    # the showcase skips the rows its rule names (d1Stage.showcase false); other callers play every row
    g.tfind("scRowAll", "d1Stage", "scene", "plCur", frm=g.p("d_sFrom"))
    g.tfind("scRowSh", "d1Stage", "scene", "plCur", filters={"showcase": "true"}, frm=g.p("d_sFrom"))
    scRowF = g.put("scRowF", g.sel("scRowSel", "isShowK", "scRowSh", "scRowAll"))
    scStep = stage("scStepG", "d_sc == 1 && d_sNx == 1")
    scRowP = g.when("scRowG", scStep, T("scRowOk", "scRowF >= 0"))
    setn(scRowP, "sr", scRowF)
    setn(scRowP, "sFrom", g.x("scFromN", "scRowF + 1"))
    setn(scRowP, "sNx", g.k(0))
    setn(scRowP, "sShow", g.k(1))
    # the showcase's operation cards (d1Ops, docs/data-schema.md §3.2): a playlist entry ops_<step> has no scene rows;
    # it shows its card (u1 sOp 1, sOr its d1Ops row) until an advance input, then the playlist goes on (sOp back to 0)
    g.tfind("opsRowF", "d1Ops", "id", "plCur")
    g.x("opsDue", "opsRowF >= 0 && d_sOp == 0")
    opsP = g.when("scOpsG", scStep, T("scOpsOk", "scRowF < 0 && opsDue"))
    setn(opsP, "sOp", g.k(1))
    setn(opsP, "sOr", "opsRowF")
    setn(opsP, "sNx", g.k(0))
    scNext = g.when("scNextG", scStep, T("scNextOk", "scRowF < 0 && !opsDue && d_sci + 1 < plN"))
    setn(scNext, "sci", g.x("sciN", "d_sci + 1"))
    setn(scNext, "sFrom", g.k(0))
    setn(scNext, "sOp", g.k(0))
    scDone = g.when("scDoneG", scStep, T("scDoneOk", "scRowF < 0 && !opsDue && d_sci + 1 >= plN"))
    setn(scDone, "sc", g.k(0))
    setn(scDone, "sNx", g.k(0))
    setn(scDone, "sOp", g.k(0))
    g.edge(scDone, "world.d1SceneDone")
    g.edge(g.when("scShowEndG", scDone, "isShowK"), "world.d1ShowEnd")    # main: back to the title
    sr = g.p("d_sr")
    sw = {}
    for col in ("who", "text", "textShow", "slot_l", "slot_c", "slot_r", "cardNo", "cardTitle"):
        sw[col] = g.tget("sw_" + col, "d1Stage", col, sr)
    # the showcase's own text of a row (d1Stage.textShow: {claim} filled for it); other callers play the plain text
    sw["text"] = g.sel("sw_textSel", "isShowK", sw.pop("textShow"), sw["text"])
    for col in ("face", "focus", "style", "spot", "grade", "zoom", "flash", "shake", "speed", "card"):
        sw[col] = g.tget("sw_" + col, "d1Stage", col, sr, "number")
    scShow = stage("scShowG", "d_sShow == 1", "sShow")
    scCard = g.when("scCardG", scShow, T("scCardOk", "sw_card == 1"))
    setn(scCard, "sAt", g.x("scCardEnd", f"now + {CARD_SECS}"))
    g.n("swHasText", g.cmp("swHasTextC", sw["text"], g.k(""), "ne"))
    scLineP = g.when("scLineG", scShow, T("scLineOk", "sw_card == 0"))
    scCardOut = stage("scCardOutG", "d_sc == 1 && d_sAt > 0 && now >= d_sAt", "sAt")
    scCardLine = g.when("scCardLineG", scCardOut, T("scCardLineOk", "swHasText"))
    setn(g.when("scCardOnG", scCardOut, T("scCardOnOk", "!swHasText")), "sNx", g.k(1))
    setn(g.when("scSkipG", f"{P}.skip", T("scSkipOk", "d_sc == 1 && d_sAt == 0 && d_sNx == 0 && d_sShow == 0")),
         "sNx", g.k(1))
    # the operation card on ui#d1debate (ui-contracts d1debate stage): its texts by d1Ops row; the table / bag chips
    g.x("opsOn", "d_sc == 1 && d_sOp == 1")
    g.edge("opsOn_t", f"{P}.ops_on")
    opsR = g.x("opsRow", "d_sOp == 1 ? d_sOr : -1")      # no card: every text empty
    opk = {}
    for col in ("stage", "title", "t1", "t2", "t3", "t4", "tNote", "b1", "b2", "b3", "b4", "bNote", "host", "tell", "op",
                "result"):
        opk[col] = g.tget(f"ops_{col}K", "d1Ops", col, opsR)
        port = {"tNote": "t_note", "bNote": "b_note"}.get(col, col)
        g.edge(g.text(f"ops_{col}T", opk[col]), f"{P}.ops_{port}")
    for f in ("t", "b"):
        g.n(f"ops{f}1N", g.cmp(f"ops{f}1C", opk[f"{f}1"], g.k(""), "ne"))
        g.n(f"ops{f}nN", g.cmp(f"ops{f}nC", opk[f"{f}Note"], g.k(""), "ne"))
        g.x(f"opsHas{f}", f"ops{f}1N || ops{f}nN")
        g.edge(f"opsHas{f}_t", f"{P}.ops_has_{f}")
    return sw, scShow, scLineP, scCardLine


def fresh_state(g: Graph, name: str, off: str) -> str:
    """E6 (V1): a state on from the step's begin (frOnP) until `off`; its truth."""
    g.node(name, "state", initial="s1", states=["s0", "s1"],
           transitions=[{"from": "*", "on": "on", "to": "s1"}, {"from": "*", "on": "off", "to": "s0"}])
    g.edge("frOnP.out", f"{name}.on")
    g.edge(off, f"{name}.off")
    return g.cmp(name + "C", f"{name}.index", g.k(1))


def gen_rounds(g: Graph, T, setn, sets, stage, langEn, start, begin, rsT, r2T, refT, lockT, stT, sw, scShow,
               scLineP, scCardLine) -> Graph:
    """The rounds: latching the engine, the lists, the choice, the lock, the playback, the ports."""

    def fresh(name: str, off: str) -> str:
        return fresh_state(g, name, off)
    rs = g.merge("rs", rsT)
    num = ["d1Round", "d1RoundLimit", "d1PlayerHp", "d1PlayerMax", "d1OppHp", "d1OppMax", "d1PCombo", "d1Hachiku",
           "d1Broken", "d1Shisshu", "d1PsychP", "d1PsychG", "d1PsychA", "d1ThreshP", "d1ThreshG", "d1ThreshA",
           "d1OverP", "d1OverG", "d1OverA", "d1Cracks", "d1GuardUsed", "d1Dying", "d1TellPartial", "d1Grade"]
    txt = ["d1Phase", "d1TellClarity", "d1TellShown1", "d1TellShown2", "d1TellStar", "d1TellCard", "d1TellAction",
           "d1LastCard", "d1Outcome", "d1CatchCard"]
    # E6 (V1): L_<x> is the latched engine value once a round is shown (Lr_<x>), the debate's initial state before
    # (the chapter's constants: ref model.initial_state); the latch and `fresh` change on the same pulse, so what runs
    # on that pulse itself reads Lr_<x>
    init = {"d1Round": 1, "d1RoundLimit": CH.max_rounds, "d1PlayerHp": CH.player_max_hp,
            "d1PlayerMax": CH.player_max_hp, "d1OppHp": CH.opp_max_hp, "d1OppMax": CH.opp_max_hp,
            "d1PsychP": CH.psych_start[0], "d1PsychG": CH.psych_start[1], "d1PsychA": CH.psych_start[2],
            "d1ThreshP": CH.psych_threshold[0], "d1ThreshG": CH.psych_threshold[1],
            "d1ThreshA": CH.psych_threshold[2], "d1Phase": "choose"}
    frR = fresh("frR", rs)
    for sig in num + txt + ["d1OppAct"]:
        g.latch("Lr_" + sig[2:], f"world.{sig}", rs)
        g.sel("L_" + sig[2:], frR, g.k(init.get(sig, "" if sig in txt or sig == "d1OppAct" else 0)), "Lr_" + sig[2:])
    g.n("frRN", frR)
    if STAGED:
        staged_latch(g, rs, frR)
    # his move this round: the test hook's when it pins one (d1OppAct), else the AI's decision (debate-engine-v2 §2.1)
    g.n("oppPinN", g.cmp("oppPinC", "L_OppAct", g.k(""), "ne"))
    g.sel("effAct", "oppPinC", "L_OppAct", "L_TellAction")
    phase_i = ssel(g, "phW", [(g.cmp("phEg", "L_Phase", g.k("endgame")), g.k(1)),
                               (g.cmp("phLs", "L_Phase", g.k("laststand")), g.k(2)),
                               (g.cmp("phOv", "L_Phase", g.k("over")), g.k(3))], g.k(0))
    g.put("modeN", phase_i)
    g.x("phNew", "modeN == 3 ? 3 : 1")
    setn(rs, "ph", "phNew")
    setn(rs, "act", g.k(0))
    setn(rs, "armed", g.k(0))
    setn(rs, "hpM", "world.d1PlayerHp")
    setn(rs, "hpO", "world.d1OppHp")
    for k in ("ev", "claim", "target"):
        sets(rs, k, g.k(""))
    setn(rs, "r2", g.k(1))
    setn(rs, "intro", g.k(0))
    # the tell's lines (ref lines.tell_lines) are chosen on the next beat; NOCUT needs to know whether a
    # claim of this round's picker that shows as sound breaks the tell's card (d1uiBreak)
    setn(rs, "cutOk", g.k(0))
    for k in ("hintK", "hintW", "hint2K", "hint2W"):
        sets(rs, k, g.k(""))
    g.node("cutEach", "atrium.coll.forEach", name="d1ClaimList")
    g.edge(rs, "cutEach.trigger")
    cuI = g.put("cuI", "cutEach.item")
    g.tfind("cuBrk", "d1uiBreak", "id", g.fmt("cuBrkId", "{a}:{b}", "Lr_TellCard", cuI))
    g.mget("cuSoph", "d1ClaimSoph", cuI)
    g.edge(g.when("cuBrkG", "cutEach.each", T("cuBrkOk", "cuBrk >= 0 && !cuSoph")),
           g.eff("cuSet", "atrium.map.set", "u1", key=g.k("cutOk"), value=g.k(1)))

    # ---- the lists (rebuilt on the next beat after a round is shown, after a choice, on a language change)
    # E6 (V1): before round 1 is shown (fresh) the lists are written empty instead (from u1None, never filled): his
    # chain and ours, the record, the picker (hidden then)
    refAny = g.merge("refAny", r2T, refT, "langEnC.true", "langEnC.false")
    refresh = g.when("refresh", refAny, T("refOk", "!frRN"))
    emptyP = g.merge("emptyP", "frOnP.out", g.when("refEmp", refAny, T("refEmpOk", "frRN")))

    def lst(name: str, port: str, source: str, fields: dict, localize: list) -> str:
        g.edge(emptyP, g.ui_list(name + "0", port, "u1None", fields, localize=localize))
        return g.ui_list(name, port, source, fields, localize=localize)
    g.put("act", g.p("d_act"))
    # evidence chips: the evidence of the claim picker's claims, in its order (抓住他的話 first)
    for coll in ("u1Ev",):
        g.edge(refresh, g.eff("clr_" + coll, "atrium.coll.clear", coll))
    for coll in ("u1EvSel", "u1Cl"):
        typ = "atrium.coll.clear" if coll == "u1Cl" else "atrium.map.clear"
        g.edge(refresh, g.eff("clr_" + coll, typ, coll))
    for coll in ("u1ClOk", "u1ClSel", "u1ClKind", "u1ClCrk", "u1ClStd", "u1ClXtr", "u1ClNote", "u1OSel", "u1PCr",
                 "u1Iss", "u1LkIss"):
        g.edge(refresh, g.eff("clr_" + coll, "atrium.map.clear", coll))
    g.node("evEach", "atrium.coll.forEach", name="d1ClaimList")
    g.edge(refresh, "evEach.trigger")
    ei = g.put("ei", "evEach.item")
    g.tget("eiEv", "d1uiClaim", "evidence", g.tfind("eiRow", "d1uiClaim", "id", ei))
    g.edge("evEach.each", g.eff("evAdd", "atrium.coll.add", "u1Ev", value="eiEv"))
    g.edge("evEach.each", g.eff("evSelSet", "atrium.map.set", "u1EvSel", key="eiEv",
                                  value=g.cmp("eiSel", "eiEv", "s_ev")))
    # E8: then the evidence of the refuted claims (greyed rows, d1ClaimVoid = ref known.void_rows), after the others
    g.node("vEvEach", "atrium.coll.forEach", name="d1ClaimVoid")
    g.edge("evEach.done", "vEvEach.trigger")
    vei = g.put("vei", "vEvEach.item")
    g.tget("veiEv", "d1uiClaim", "evidence", g.tfind("veiRow", "d1uiClaim", "id", vei))
    g.edge("vEvEach.each", g.eff("vEvAdd", "atrium.coll.add", "u1Ev", value="veiEv"))
    g.edge("vEvEach.each", g.eff("vEvSelSet", "atrium.map.set", "u1EvSel", key="veiEv",
                                   value=g.cmp("veiSel", "veiEv", "s_ev")))
    if STAGED:
        staged_ev_lists(g, T, lst, refresh)
    else:
        g.edge("vEvEach.done", lst("evList", f"ui.{UI}.ev_list", "u1Ev",
                                        {"id": "item", "name": tref("d1uiEv", "id", "name"), "sel": "map:u1EvSel"},
                                        localize=["name"]))
    # claims of the chosen evidence; ok = the current action may use it (argue: not standing; the others: not
    # 抓住他的話, an argue option only)
    g.node("clEach", "atrium.coll.forEach", name="d1ClaimList")
    g.edge(refresh, "clEach.trigger")
    ci = g.put("ci", "clEach.item")
    crow = g.tfind("ciRow", "d1uiClaim", "id", ci)
    g.tget("ciEv", "d1uiClaim", "evidence", crow)
    g.tget("ciCatch", "d1uiClaim", "catch", crow, "number")
    g.tget("ciPsych", "d1uiClaim", "psych", crow, "number")
    g.tget("ciPriv", "d1uiClaim", "private", crow, "number")
    g.mget("ciStand", "d1ClaimStand", ci)
    g.mget("ciSoph", "d1ClaimSoph", ci)
    g.mget("ciCrack", "d1ClaimCrack", ci)
    g.n("ciInN", g.cmp("ciIn", "ciEv", "s_ev"))
    # the issues of the claims that can still be linked this round (the Break-ready hint, ruling d)
    g.tget("ciIss", "d1uiClaim", "issue", crow)
    g.edge(g.when("ciLkG", "clEach.each", T("ciLk", "!ciStand")),
           g.eff("clLk", "atrium.map.set", "u1LkIss", key="ciIss", value=g.k(1)))
    g.x("ciOk", "act == 1 ? !ciStand : (act == 2 || act == 3 || act == 5 || act == 7) ? !ciCatch : 0")
    clG = g.when("clG", "clEach.each", "ciIn.out")
    g.edge(clG, g.eff("clAdd", "atrium.coll.add", "u1Cl", value=ci))
    g.edge(clG, g.eff("clOk", "atrium.map.set", "u1ClOk", key=ci, value="ciOk"))
    g.edge(clG, g.eff("clSel", "atrium.map.set", "u1ClSel", key=ci, value=g.cmp("ciSel", ci, "s_claim")))
    kind = g.sel("ciKindK", g.b("ciSophB", "ciSoph"), g.k("UI_V2_CLAIM_SOPH"), g.k("UI_V2_CLAIM_SOUND"))
    g.edge(clG, g.eff("clKind", "atrium.map.set", "u1ClKind", key=ci, value=kind))
    g.edge(clG, g.eff("clCrk", "atrium.map.set", "u1ClCrk", key=ci,
                      value=g.sel("ciCrkK", g.b("ciCrkB", "ciCrack"), g.k("UI_V2_CLAIM_CRACK"), g.k(""))))
    g.edge(clG, g.eff("clStd", "atrium.map.set", "u1ClStd", key=ci,
                      value=g.sel("ciStdK", g.b("ciStdB", "ciStand"), g.k("UI_V2_CLAIM_ON_CHAIN"), g.k(""))))
    xtr = ssel(g, "ciXtr", [(g.b("ciPsB", "ciPsych"), g.k("UI_V2_CLAIM_PSYCH")),
                            (g.b("ciPrB", "ciPriv"), g.k("UI_V2_CLAIM_PRIVATE"))], g.k(""))
    g.edge(clG, g.eff("clXtr", "atrium.map.set", "u1ClXtr", key=ci, value=xtr))
    # E8: a claim knocked off her chain that may be raised again (ref known.restate): UI_V2_CLAIM_RESTATE
    g.mget("ciKnock", "d1State", g.fmt("ciKnK", "kc_{a}", ci))
    g.x("ciRestate", "ciKnock > 0 && !ciStand && !ciCatch")
    g.edge(clG, g.eff("clNote", "atrium.map.set", "u1ClNote", key=ci,
                      value=g.sel("ciNoteK", "ciRestate_t", g.k("UI_V2_CLAIM_RESTATE"), g.k(""))))
    # E8: the refuted claims of the chosen evidence after the others, greyed (ok 0) with UI_V2_CLAIM_VOID
    g.node("vcEach", "atrium.coll.forEach", name="d1ClaimVoid")
    g.edge("clEach.done", "vcEach.trigger")
    vc = g.put("vc", "vcEach.item")
    g.tget("vcEv", "d1uiClaim", "evidence", g.tfind("vcRow", "d1uiClaim", "id", vc))
    vcG = g.when("vcG", "vcEach.each", g.cmp("vcIn", "vcEv", "s_ev"))
    g.mget("vcSoph", "d1ClaimSoph", vc)
    for nm, coll, val in (("vcAdd", "u1Cl", None), ("vcOk", "u1ClOk", g.k(0)), ("vcSel", "u1ClSel", g.k(False)),
                          ("vcKind", "u1ClKind", g.sel("vcKindK", g.b("vcSophB", "vcSoph"), g.k("UI_V2_CLAIM_SOPH"),
                                                       g.k("UI_V2_CLAIM_SOUND"))),
                          ("vcCrk", "u1ClCrk", g.k("")), ("vcStd", "u1ClStd", g.k("")), ("vcXtr", "u1ClXtr", g.k("")),
                          ("vcNote", "u1ClNote", g.k("UI_V2_CLAIM_VOID"))):
        if val is None:
            g.edge(vcG, g.eff(nm, "atrium.coll.add", coll, value=vc))
        else:
            g.edge(vcG, g.eff(nm, "atrium.map.set", coll, key=vc, value=val))
    g.edge("vcEach.done", lst("clList", f"ui.{UI}.claims", "u1Cl",
                                    {"id": "item", "label": tref("d1uiClaim", "id", "label"),
                                     "issue": tref("d1uiClaim", "id", "issue"), "kind": "map:u1ClKind",
                                     "soph": "map:d1ClaimSoph", "crack": "map:u1ClCrk", "stand": "map:u1ClStd",
                                     "extra": "map:u1ClXtr", "note": "map:u1ClNote", "ok": "map:u1ClOk",
                                     "sel": "map:u1ClSel"},
                                    localize=["label", "issue", "kind", "crack", "stand", "extra", "note"]))
    # his chain (sel = the chosen target)
    g.node("ocEach", "atrium.coll.forEach", name="d1OChain")
    g.edge(refresh, "ocEach.trigger")
    g.edge("ocEach.each", g.eff("ocSel", "atrium.map.set", "u1OSel", key="ocEach.item",
                                  value=g.cmp("ocSelC", "ocEach.item", "s_target")))
    g.edge("ocEach.done", lst("ocList", f"ui.{UI}.ochain", "d1OChain",
                                    {"id": "item", "label": tref("d1uiCard", "id", "short"),
                                     "issue": tref("d1uiCard", "id", "issue"), "sel": "map:u1OSel"},
                                    localize=["label", "issue"]))
    # our chain (crack = d1State pk_<claim>); u1Iss = the issues it covers (論破進度)
    g.node("pcEach", "atrium.coll.forEach", name="d1PChain")
    g.edge(refresh, "pcEach.trigger")
    pi = g.put("pi", "pcEach.item")
    g.mget("piCrack", "d1State", g.fmt("piKey", "pk_{a}", pi))
    g.edge("pcEach.each", g.eff("pcCr", "atrium.map.set", "u1PCr", key=pi, value="piCrack"))
    g.tget("piIss", "d1uiClaim", "issue", g.tfind("piRow", "d1uiClaim", "id", pi))
    g.edge("pcEach.each", g.eff("pcIss", "atrium.map.set", "u1Iss", key="piIss", value=g.k(1)))
    g.edge("pcEach.done", lst("pcList", f"ui.{UI}.pchain", "d1PChain",
                                    {"id": "item", "label": tref("d1uiClaim", "id", "short"),
                                     "issue": tref("d1uiClaim", "id", "issue"), "crack": "map:u1PCr"},
                                    localize=["label", "issue"]))
    # the public record (rows added at each lock; standing / knocked down read now)
    g.node("rcEach", "atrium.coll.forEach", name="u1Rec")
    g.edge(refresh, "rcEach.trigger")
    rk = g.put("rk", "rcEach.item")
    g.mget("rkId", "u1RecId", rk)
    g.mget("rkU", "u1RecU", rk)
    g.mget("rkStand", "d1ClaimStand", "rkId")
    g.n("rkArgN", g.cmp("rkArg", "rkU", g.k("")))
    g.tget("rkCatch", "d1uiClaim", "catch", g.tfind("rkRow", "d1uiClaim", "id", "rkId"), "number")
    st = ssel(g, "rkSt", [(g.b("rkNoSt", g.x("rkNoStN", "!rkArgN || rkCatch")), g.k("")),
                          (g.b("rkStB", "rkStand"), g.k("UI_V2_RECORD_STANDING"))], g.k("UI_V2_RECORD_DOWN"))
    g.edge("rcEach.each", g.eff("rcSt", "atrium.map.set", "u1RecSt", key=rk, value=st))
    # the round as text (UI_DEB_ROUND), in the language of the moment: the list is rebuilt on a language change
    g.mget("rkN", "u1RecN", rk)
    g.edge("rcEach.each", g.eff("rcNT", "atrium.map.set", "u1RecNT", key=rk,
                                  value=g.textf("rkNT", key="UI_DEB_ROUND", n="rkN")))
    g.edge("rcEach.done", lst("rcList", f"ui.{UI}.record", "u1Rec",
                                    {"n": "map:u1RecNT", "label": "map:u1RecL", "use": "map:u1RecU",
                                     "soph": "map:u1RecS", "crack": "map:u1RecC", "state": "map:u1RecSt"},
                                    localize=["label", "use", "soph", "crack", "state"]))

    # ---- what can be chosen
    g.count("ocN", "d1OChain")
    g.count("pcN", "d1PChain")
    g.count("issN", "u1Iss")
    g.x("inOk", "d_ph == 1")
    g.x("needClaim", " || ".join(f"act == {a}" for a in CLAIM_ACTS))
    g.x("needTgt", "act == 3")
    g.x("canLock", "inOk && (act == 4 || act == 6 || (needClaim && hasClaimN && (!needTgt || hasTgtN)))")
    g.x("guardOk", "inOk && modeN == 0 && !L_GuardUsed")
    # pick_act
    g.put("aV", f"{P}.pick_act")
    g.x("aOk", "inOk && ((modeN == 0 && (aV == 1 || aV == 2 || aV == 4 || (aV == 3 && ocN > 0))) || "
               "(modeN == 1 && (aV == 5 || aV == 6)) || (modeN == 2 && (aV == 7 || aV == 6)))")
    aP = g.when("aG", f"{P}.pick_act.emitted", "aOk_t")
    setn(aP, "act", "aV")
    sets(aP, "claim", g.k(""))
    sets(aP, "target", g.k(""))
    g.cget("ev0", "u1Ev", g.k(0))
    sets(g.when("aEvG", aP, T("aEvN", "!hasEvN")), "ev", "ev0")
    # the private view (d1PrivNote, set on the evidence list, ch §13): the claim picker starts on that claim when the
    # evidence is chosen and the action may use it (in the list, not standing for argue)
    evNow = g.sel("evNow", "hasEvC.out", g.fmt("evNowA", "{a}", "s_ev"), g.fmt("evNowB", "{a}", "ev0"))
    for nm, evk, actv in (("pnA", evNow, "aV"), ("pnE", f"{P}.pick_ev", "act")):
        g.mget(nm, "d1PrivNote", evk)
        g.n(nm + "Has", g.cmp(nm + "HasC", nm, g.k(""), "ne"))
        g.n(nm + "In", g.contains(nm + "InC", "d1ClaimList", nm))
        g.mget(nm + "Std", "d1ClaimStand", nm)
        g.x(nm + "Ok", f"{nm}Has && {nm}In && (" + " || ".join(f"{actv} == {a}" for a in CLAIM_ACTS)
            + f") && ({actv} != 1 || !{nm}Std)")
    sets(g.when("aPnG", aP, "pnAOk_t"), "claim", "pnA")
    setn(aP, "ref", g.k(1))
    # pick_ev
    evP = g.when("evG", f"{P}.pick_ev.emitted", "inOk_t")
    sets(evP, "ev", f"{P}.pick_ev")
    sets(evP, "claim", g.k(""))      # a claim of the evidence chosen before does not stay chosen (its private view may)
    sets(g.when("ePnG", evP, "pnEOk_t"), "claim", "pnE")
    setn(evP, "ref", g.k(1))
    # pick_claim (only an enabled one)
    g.mget("cOkV", "u1ClOk", f"{P}.pick_claim")
    cP = g.when("cG", f"{P}.pick_claim.emitted", T("cOk", "inOk && needClaim && cOkV == 1"))
    sets(cP, "claim", f"{P}.pick_claim")
    setn(cP, "ref", g.k(1))
    # pick_target (dismantle; §7.5 optional)
    g.n("tOnN", g.contains("tOnC", "d1OChain", f"{P}.pick_target"))
    tP = g.when("tG", f"{P}.pick_target.emitted", T("tOk", "inOk && (act == 3 || act == 7) && tOnN"))
    sets(tP, "target", f"{P}.pick_target")
    setn(tP, "ref", g.k(1))
    # guard (援護, once per debate, armed before the lock)
    setn(g.when("gG", f"{P}.guard", "guardOk_t"), "armed", g.x("armT", "1 - d_armed"))

    # ---- lock: the command on the bus (the engine runs later in this tick), then the pulse
    g.edge(g.lookup("cmdKind", ACTS, "act"), "world.d1CmdKind")
    g.edge(g.sel("cmdClaim", "needClaim_t", "s_claim", g.k("")), "world.d1CmdClaim")
    g.edge(g.sel("cmdTgt", T("useTgt", "act == 3 || act == 7"), "s_target", g.k("")), "world.d1CmdTarget")
    g.edge(g.x("cmdGuard", "modeN == 0 && d_armed"), "world.d1CmdGuard")
    lP = g.when("lockG", f"{P}.lock", "canLock_t")
    g.edge(lP, "world.d1Lock")
    setn(lP, "ph", g.k(2))
    setn(lP, "lockAt", "soon")
    # the claim's sophistry as it was when chosen (d1ClaimSoph already holds the next round's during playback)
    g.mget("lkSoph", "d1ClaimSoph", "s_claim")
    setn(lP, "soph", g.x("lkSophN", "needClaim && lkSoph"))
    g.mget("lkCrk", "d1ClaimCrack", "s_claim")
    setn(lP, "crk", g.x("lkCrkN", "needClaim && lkCrk"))     # staged: cleared again for a held round (staged_lock)
    g.n("isP1aN", g.cmp("isP1aC", "s_claim", g.k("P1A")))
    g.n("isP1bN", g.cmp("isP1bC", "s_claim", g.k("P1B")))
    g.x("isP1", "isP1aN || isP1bN")
    said = "needClaim"
    if STAGED:
        staged_lock(g, T, setn, lP)
        said = "needClaim && !heldNow"      # §16.4: a noted / refused claim is not said
    setn(lP, "p1f", g.x("p1fN", f"{said} && isP1 && !d_p1u"))
    setn(lP, "p1u", g.x("p1uN", f"d_p1u || ({said} && isP1)"))
    # the public record: one row per claim used (ref RecordEntry: soph / red crack as displayed when chosen)
    g.count("recN", "u1Rec")
    rkey = g.fmt("recKey", "r{a}", "recN")
    rP = g.when("recG", lP, T("recOn", said) if STAGED else "needClaim_t")
    g.edge(rP, g.eff("recAdd", "atrium.coll.add", "u1Rec", value=rkey))
    crow2 = g.tfind("scRow", "d1uiClaim", "id", "s_claim")
    g.tget("scLabel", "d1uiClaim", "label", crow2)
    g.tget("scShort", "d1uiClaim", "short", crow2)     # E6 V4: the public record and the chains use the short label
    g.tget("scLine", "d1uiClaim", "line", crow2)
    g.tget("scIssueName", "d1uiClaim", "issueName", crow2)
    g.mget("scSoph", "d1ClaimSoph", "s_claim")
    g.mget("scCrack", "d1ClaimCrack", "s_claim")
    use = g.lookup("recUse", ["", "", "UI_V2_RECORD_REBUT", "UI_V2_RECORD_REBUT", "", "UI_V2_RECORD_REBUT", "",
                              "UI_V2_RECORD_REBUT"], "act")
    for coll, val in (("u1RecId", "s_claim"), ("u1RecN", "L_Round"), ("u1RecL", "scShort"), ("u1RecU", use),
                      ("u1RecS", g.sel("recS", g.b("recSB", "scSoph"), g.k("UI_V2_CLAIM_SOPH"), g.k(""))),
                      ("u1RecC", g.sel("recC", g.b("recCB", "scCrack"), g.k("UI_V2_LINK_CRACKED"), g.k("")))):
        g.edge(rP, g.eff(f"rec_{coll}", "atrium.map.set", coll, key=rkey, value=val))
    # E7: the first record row of each claim (the earliest contradiction picks his catch line, ref lines.excl_other)
    g.n("usedHasN", g.mhas("usedHas", "u1Used", "s_claim"))
    g.edge(g.when("usedG", rP, T("usedNew", "!usedHasN")),
           g.eff("usedSet", "atrium.map.set", "u1Used", key="s_claim", value="recN"))

    # ---- playback of the round's records (d1Events, debate-engine-v2 §2.3): pb 1 fetch, 2 play, 3 wait
    setn(lockT, "ev", g.k(0))
    setn(lockT, "pb", g.k(1))
    if STAGED:
        staged_lookahead(g, lockT)
    for k in ("intBlk", "rmN", "patD", "tail", "sub", "intro", "gsv"):
        setn(lockT, k, g.k(0))
    stepP = stage("fetchG", "d_pb == 1")
    # the first clash's beat was played on the record before: from the next record on it is done
    clsF = g.when("clsFG", stepP, T("clsFOn", "d_clsP == 1"))
    setn(clsF, "clsh", g.k(1))
    setn(clsF, "clsP", g.k(0))
    # E5: the same for the once-per-debate state lines (ART_HACHIKU, SHF_SHAKEN), played on the record before
    for flag, pend in (("hkA", "hkP"), ("shk", "shkP"), ("nb", "nbP")):
        fp = g.when(f"{pend}FG", stepP, T(f"{pend}FOn", f"d_{pend} == 1"))
        setn(fp, flag, g.k(1))
        setn(fp, pend, g.k(0))
    def tails_calc() -> None:
        g.n("outOver", g.cmp("outOverC", "world.d1Outcome", g.k(""), "ne"))
        g.put("hkNowN", "world.d1Hachiku")
        g.tget("scPsych", "d1uiClaim", "psych", "scRow", "number")
        g.tget("scPriv", "d1uiClaim", "private", "scRow", "number")
        g.tget("scPerson", "d1uiClaim", "person", "scRow")
        g.n("pvDone", g.mhas("pvDoneH", "u1Pv", "s_claim"))
        g.x("usedClaim", "(" + " || ".join(f"act == {a}" for a in CLAIM_ACTS) + ") && hasClaimN"
            + (" && !d_held" if STAGED else ""))       # staged: a noted / refused claim is not said (§5.2)
        conds = ["modeN == 0 && !outOver && L_Hachiku >= 1 && hkNowN == L_Hachiku",
                 "usedClaim && scPsych == 1 && !d_psn",
                 "usedClaim && scPriv == 1 && !pvDone",
                 "modeN == 0 && !outOver && d_armed && !d_gsv"]
        nxt = "0"
        for i in range(len(TAILS), 0, -1):
            nxt = f"(d_tail < {i} && ({conds[i - 1]})) ? {i} : {nxt}"
        g.x("tailNext", nxt)
        g.x("tailWant", "tailNext > 0")
    g.count("evCnt", "d1Events")
    g.cget("evRec", "d1Events", "d_ev")
    if STAGED:
        # the round's tail goes before the stage's end (ref lines.round_steps; SPEC-QUESTION D15): nxSE = the record
        # after the one just played is stageEnd
        tails_calc()
        more = g.when("moreG", stepP, T("more", "d_ev < evCnt && !(d_nxSE == 1 && tailWant)"))
        for k in ("intro", "zPre", "zPost"):
            setn(more, k, g.k(0))
    else:
        more = g.when("moreG", stepP, T("more", "d_ev < evCnt"))
    g.edge(more, g.eff("fClr", "atrium.coll.clear", "u1F"))
    g.edge(more, g.eff("nClr", "atrium.coll.clear", "u1N"))
    g.edge(more, add_all(g, "fAdd", "u1F", "evRec", "|"))
    g.edge(more, add_all(g, "nAdd", "u1N", "evRec", "|"))
    # the record after it (one record of lookahead: what follows decides some lines, debate-engine-v2 §2.3 order)
    g.cget("evRecNx", "d1Events", g.x("evNxI", "d_ev + 1"))
    g.edge(more, g.eff("gClr", "atrium.coll.clear", "u1G"))
    g.edge(more, g.eff("gnClr", "atrium.coll.clear", "u1GN"))
    g.edge(more, add_all(g, "gAdd", "u1G", "evRecNx", "|"))
    g.edge(more, add_all(g, "gnAdd", "u1GN", "evRecNx", "|"))
    setn(more, "ev", g.x("evNext", "d_ev + 1"))
    setn(more, "pb", g.k(2))
    # After the last record, the tail steps (TAILS, ref lines.round_steps), each one when its condition holds: E4 破竹
    # held this round (≥ 1 layer, no layer added, not reset; a normal round that the debate goes on after); E5 the
    # debate's first psych card, a private matter said (once per claim), cover set and not triggered (a normal round
    # the debate goes on after). The record lists are emptied, so only the tail line matches; u1.tail = the tail step
    # shown (1-4), the next fetch looks for the next one after it.
    if not STAGED:
        tails_calc()
    tailP = g.when("tailG", stepP, T("tailGo", "!more && tailWant"))
    for coll in ("u1F", "u1N", "u1G", "u1GN"):
        g.edge(tailP, g.eff(f"tClr_{coll}", "atrium.coll.clear", coll))
    setn(tailP, "tail", "tailNext")
    setn(tailP, "pb", g.k(2))
    endT = g.when("evDone", stepP, T("evOver", "!more && !tailWant"))
    if STAGED:
        g.x("endSoon", f"now + {HOLD}")
        staged_end(g, T, setn, sets, endT, stage)
    else:
        setn(endT, "pb", g.k(0))
        setn(endT, "intro", g.k(0))
        g.x("endSoon", f"now + {HOLD}")
        setn(endT, "rsAt", "endSoon")
        # the debate is over and played out: S07's lines after it on the vn (dialogue: world.d1Cue); when they end
        # the step is done and the result step (S08, v2 demo 4.4) follows
        g.edge(g.when("endOutG", endT, T("endOut", "outOver")), "world.debEnd")
        g.edge(g.sel("d1CueV", g.cmp("d1CueWin", "world.d1Outcome", g.k("win")), g.k("postWin"), g.k("postLose")),
               "world.d1Cue")
    if STAGED:
        parseRaw = stage("parseG", "d_pb == 2")      # gated below (staged_parse), once the record's kind is known
    else:
        parse = stage("parseG", "d_pb == 2")
        setn(parse, "pb", g.k(3))
    # a step that shows text (a spoken line, a system line, narration) waits for the player (u1.wt, set when it is
    # parsed); a step without text goes on after its dwell. The advance input (ui#d1debate.skip: a click on the
    # screen, Space) ends either at once.
    # staged: pb 6 = a record's scene after its main step is done (staged_player): its steps go on from there
    waitP = stage("waitG", "(d_pb == 3 && !d_wt && now >= d_pbAt) || d_pb == 6" if STAGED else
                  "d_pb == 3 && !d_wt && now >= d_pbAt")
    skipP = g.when("skipG", f"{P}.skip", T("skipOn", "d_ph == 2 && d_pb == 3"))
    setn(skipP, "pbAt", "now")
    setn(skipP, "wt", g.k(0))
    for k in range(11):
        g.cget(f"f{k}", "u1F", g.k(k))
        g.cget(f"n{k}", "u1N", g.k(k))
    g.cget("g0", "u1G", g.k(0))
    g.cget("g2", "u1G", g.k(2))
    g.cget("gn5", "u1GN", g.k(5))
    kinds = ["round", "pAttach", "oAttach", "pDmg", "oDmg", "oHeal", "reraise", "refuted", "blocked", "intercept",
             "dismantle", "guardSaved", "broken", "hachiku", "shisshu", "crossed", "ronpa", "reverseRonpa",
             "endgame", "lastCard", "lastStand", "over", "stall", "healVoid", "lastCardRemoved", "exposed"]
    if STAGED:
        kinds += list(STAGED_KINDS)
    for kd in kinds:
        g.n("k_" + kd, g.cmp("kc_" + kd, "f0", g.k(kd)))

    def isS(name: str, port: str, val: str) -> str:
        g.n(name, g.cmp(name + "C", port, g.k(val)))
        return name
    for c in ("argument", "exposed", "refuted", "contradiction", "whiff", "fact_miss", "stalemate", "stall_repeat",
              "bad_cut", "dying", "last_card", "intercept", "dismantle"):
        isS("c_" + c, "f2", c)
    isS("hisForce", "effAct", "force")
    for kd in ("oDmg", "oAttach", "oHeal", "healVoid", "lastCard", "lastCardRemoved", "dismantle"):
        isS("nx_" + kd, "g0", kd)
    # the card of the next record (a failed 拆台: its dismantle record follows the damage)
    g.tget("nxFact", "d1uiCard", "fact", g.tfind("nxRow", "d1uiCard", "id", "g2"), "number")
    isS("stVsRebut", "f1", "rebut")
    isS("ovSecZero", "f3", "second_zero")
    for v in ("P", "G", "A"):
        isS("x" + v, "f1", v)
    isS("egZero", "f1", "zero")
    isS("ovWin", "f1", "win")
    isS("rsSurr", "f3", "surrender")
    isS("rsLimit", "f3", "round_limit")
    g.n("knownN", g.cmp("knownC", "f3", g.k(""), "ne"))
    g.n("prevN", g.cmp("prevC", "f10", g.k(""), "ne"))
    # cards and claims named by the record
    card = g.sel("recCard", T("cardF2", "k_intercept || k_dismantle"), g.fmt("f2s", "{a}", "f2"), g.fmt("f1s", "{a}", "f1"))
    krow = g.tfind("kRow", "d1uiCard", "id", card)
    for c in ("state", "push", "retract", "down", "kind", "label"):
        g.tget("k_" + c + "K", "d1uiCard", c, krow)
    g.tget("k_keyK", "d1uiCard", "key", krow, "number")
    isS("cardUnfav", "k_kindK", "unfav")
    g.tget("tgtLabel", "d1uiCard", "label", g.tfind("tgRow", "d1uiCard", "id", "s_target"))
    g.tget("f2Label", "d1uiCard", "label", g.tfind("f2Row", "d1uiCard", "id", "f2"))
    g.tget("f1IssueName", "d1uiClaim", "issueName", g.tfind("f1Row", "d1uiClaim", "id", "f1"))
    linkRow = g.tfind("lkRow", "d1uiLine", "id", g.fmt("lkId", "LINK:{a}:{b}", "f10", "f1"))
    g.tget("lkKey", "d1uiLine", "key", linkRow)
    g.x("lkOk", "lkRow >= 0 && prevN")
    cutRow = g.tfind("cuRow", "d1uiLine", "id", g.fmt("cuId", "CUT:{a}:{b}", "f1", "f2"))
    g.tget("cuKey", "d1uiLine", "key", cutRow)
    g.x("cuOk", "cuRow >= 0")
    # his reaction to a link landing: REACT_D01_<claim>, else the sophistry one, else the one of its issue
    reRow = g.tfind("reRow", "d1uiLine", "id", g.fmt("reId", "REACT:{a}", "f1"))
    g.tget("reKey", "d1uiLine", "key", reRow)
    g.tget("reIss", "d1uiClaim", "react", "f1Row")
    react = g.sel("reLine", T("reOwn", "reRow >= 0"), "reKey",
                  g.sel("reGen", g.b("f1SophB", g.p("d_soph")), g.k("REACT_D01_SOPH"), "reIss"))
    # a link of his knocked down: a fact (only sophistry does that) / a lie by sophistry / the claim's own cut line
    g.tget("k_factK", "d1uiCard", "fact", krow, "number")
    g.put("myClaimSoph", g.p("d_soph"))
    g.x("rcFactI", "L_Round - 2 * floor(L_Round / 2)")
    factLine = g.sel("factLine", T("factOdd", "rcFactI == 1"), g.k("REACT_D01_FACT_SOPH_1"),
                     g.k("REACT_D01_FACT_SOPH_2"))
    knocked = ssel(g, "knLine", [(T("knFact", "k_factK"), factLine),
                                 (T("knSoph", "myClaimSoph"), g.k("REACT_D01_LIE_SOPH")),
                                 (T("knCut", "cuOk && k_intercept"), "cuKey")], "k_downK")
    g.x("fogI", "(L_Round - 1) - 3 * floor((L_Round - 1) / 3)")
    fog = g.lookup("fogK", ["FOG_D01_1", "FOG_D01_2", "FOG_D01_3"], "fogI")
    hkLine = g.lookup("hkK", ["", "STATE_D01_SHF_HACHIKU_1", "STATE_D01_SHF_HACHIKU_2", "STATE_D01_SHF_HACHIKU_3"],
                      g.x("hkI", "clamp(n2, 0, 3)"))
    claim_act = " || ".join(f"act == {a}" for a in CLAIM_ACTS)

    # ---- the extra steps (v2 demo 4.3, EXTRAS; ref lines.round_steps)
    for cid in ("09A", "06B", "06C", "07A"):
        g.n(f"isC{cid}", g.cmp(f"isC{cid}C", "s_claim", g.k(cid)))
    for cid in ("09A", "02C", "07A"):
        g.n(f"isF{cid}", g.cmp(f"isF{cid}C", "f1", g.k(cid)))
    g.n("carE07", g.contains("carE07C", "d1Carry", g.k(KITCHEN[0])))
    g.tget("scAppr", "d1uiClaim", "appr", "scRow")
    g.n("apHas", g.cmp("apHasC", "scAppr", g.k(""), "ne"))
    g.n("apIn", g.contains("apInC", "d1Appraised", "scAppr"))
    g.x("apSoph", "myClaimSoph && apHas && apIn")
    g.x("clashRec", "k_pDmg && c_argument && d_pat")
    g.x("lcRec", "k_pDmg && c_last_card")
    g.n("lcP05", g.cmp("lcP05C", "L_LastCard", g.k("P05")))
    g.tget("lcStateK", "d1uiCard", "state", g.tfind("xLcRow", "d1uiCard", "id", "L_LastCard"))
    g.x("lcEnd", "(k_lastCard && n2 == 0 && n3 == 0 && !nx_lastCardRemoved) || (k_lastCardRemoved && !nx_lastCardRemoved)")
    rfRow = g.tfind("rfRow", "d1uiRefute", "id", "f2")
    g.tget("rfKitN", "d1uiRefute", "kitchen", rfRow, "number")
    g.tget("rfItemK", "d1uiRefute", "item", rfRow)
    g.tget("rfPlaceK", "d1uiRefute", "place", rfRow)
    g.x("rfHas", "rfRow >= 0")
    g.x("rfKit", "rfRow >= 0 && rfKitN == 1")
    g.put("dyNow", "world.d1Dying")
    # E7: the Break's way (ronpa|chain or ronpa|keystone); her chain long enough without 破防 at the round's end (the
    # engine's state after the round: 破防 lasts through round broken_until); his catch of a contradiction: the
    # earliest of her record's claims this one contradicts (d1uiExcl, u1Used = each claim's first record row)
    isS("viaChain", "f1", "chain")
    # E8: her cut landed this round (the round's records hold `intercept|<claim>|<card>|1|<keystone Break>|0`) and
    # whether the card is the keystone: the opener (ref lines.cut_open; u1 co = _1 / _2 played, coK = _3 played)
    land, keyl = [], []
    for cid, cd in CH.cards.items():
        for kb in (0, 1):
            nm = f"coH{cid.replace(chr(39), 'r')}{kb}"     # staged: a retraction card's id has a '

            g.n(nm, g.contains(nm + "C", "d1Events", g.fmt(nm + "F", f"intercept|{{a}}|{cid}|1|{kb}|0", "s_claim")))
            land.append(nm)
            if cd.keystone:
                keyl.append(nm)
    g.x("coLand", " || ".join(land))
    g.x("coKeyOn", "(" + " || ".join(keyl or ["0"]) + ") && !d_coK")
    g.x("coI", "coKeyOn ? 2 : d_co - 2 * floor(d_co / 2)")
    g.lookup("coKey", list(LN.CUT_OPEN) + [LN.CUT_OPEN_KEY], "coI")
    g.put("bkUntil", "world.d1BrokenUntil")
    if STAGED:      # ref lines.nobreak_staged: only in the final stage, the links §16.7 asks for (none: never)
        g.put("nbLinksF", "world.d1sLinksFinal")
        g.put("nbNeed", "world.d1sBreakNeed")
        g.n("nbNoneN", g.cmp("nbNoneC", "world.d1sBreakRow", g.k("none")))
        g.x("nbNow", "Ls_StageFinal == 1 && !nbNoneN && nbLinksF >= nbNeed && bkUntil < L_Round")
    else:
        g.x("nbNow", f"pcN >= {CH.ronpa_len} && bkUntil < L_Round")
    exRow = g.tfind("exRow", "d1uiExcl", "id", "s_claim")
    if STAGED:
        excl_pick(g, T, "ex", "exRow")
    for i in (() if STAGED else (1, 2)):
        g.tget(f"exX{i}", "d1uiExcl", f"x{i}", exRow)
        g.tget(f"exC{i}", "d1uiExcl", f"catch{i}", exRow)
        g.tget(f"exS{i}", "d1uiExcl", f"sell{i}", exRow)
        g.n(f"exH{i}", g.mhas(f"exHm{i}", "u1Used", f"exX{i}"))
        g.mget(f"exI{i}", "u1Used", f"exX{i}")
    if not STAGED:
        g.x("exUse1", "exH1 && (!exH2 || exI1 < exI2)")
        g.x("exHas", "exRow >= 0 && (exH1 || exH2)")
        g.sel("exCatchK", g.b("exUse1B", "exUse1"), "exC1", "exC2")
        g.sel("exSellK", "exUse1B", "exS1", "exS2")
    pos = {"pre": [], "post": []}
    XS = extras_list()
    if STAGED:
        staged_extras_values(g, T)
    for nm, where, cond, _, _ in XS:
        g.x(nm + "C", f"({cond}) ? 1 : 0")
        g.x(nm + "P", " + ".join(pos[where]) or "0")
        pos[where].append(nm + "C")
    g.x("preN", " + ".join(pos["pre"]))
    g.x("postN", " + ".join(pos["post"]))
    g.x("subTotal", "preN + 1 + postN")
    g.x("isMain", "d_sub == preN")
    post_hold = ""
    if STAGED:
        parse = staged_parse(g, T, setn, sets, parseRaw, waitP)
        setn(parse, "pb", g.k(3))
        post_hold = " && !postWant"
    # the record's steps: its extra steps before the main one, the main one, its extra steps after (EXTRAS)
    subNx = g.when("subNxG", waitP, T("subMore", "d_sub + 1 < subTotal" + post_hold))
    setn(subNx, "sub", g.x("subNext", "d_sub + 1"))
    setn(subNx, "pb", g.k(2))
    subEnd = g.when("subEndG", waitP, T("subDone", "d_sub + 1 >= subTotal" + post_hold))
    setn(subEnd, "sub", g.k(0))
    setn(subEnd, "pb", g.k(1))
    ex_sp, ex_sy = [], []
    for nm, where, cond, who, key in XS:
        at = f"{nm}P" if where == "pre" else f"preN + 1 + {nm}P"
        c = T(nm + "S", f"{nm}C == 1 && d_sub == {at}")
        line_k = key[1:] if key.startswith("@") else g.k(key)
        if who is None:
            ex_sy.append((c, key))
        else:
            ex_sp.append((c, g.k(who), line_k))
    if STAGED:
        sw, scShow, scLineP, scCardLine = staged_player(g, T, setn, sets, stage, drama_data())
        # the psych note / private matter of the recalled claim are told once (its extra steps)
        setn(g.when("rcPsnG", parse, "xRcPS_t"), "psn", g.k(1))
        g.edge(g.when("rcPvG", parse, "xRcVS_t"),
               g.eff("rcPvSet", "atrium.map.set", "u1Pv", key="rcF1", value=g.k(True)))

    def MN(name: str, expr: str) -> str:
        """A condition of the record's main step."""
        return T(name, f"isMain && ({expr})")
    if STAGED:
        g.n("f0None", g.cmp("f0NoneC", "f0", g.k("")))
        g.x("tailStep", "f0None && d_intro == 0")

    # spoken line: (condition, speaker key, line key)
    SH, CE, AR = g.k("SPK_SHEREFOX"), g.k("SPK_D01_CEDRIC"), g.k("SPK_ARTHUR")
    # staged: the round's claim scene holds her line, his reaction to the link and his knocked-down line (u1 zCS1 =
    # its index row + 1, 0 none); after a do:break scene his re-raise line is not played (ref lines.round_steps)
    SC = " && d_zCS1 == 0" if STAGED else ""
    speech = ex_sp + [
        (MN("sp1", f"k_round && ({claim_act}) && hasClaimN{SC}"), SH, "scLine"),
        (MN("sp2", "k_round && act == 4"), SH, fog),
        (MN("sp3", f"k_pAttach && lkOk{SC}"), SH, "lkKey"),
        (MN("sp3b", f"k_pAttach && !lkOk{SC}"), CE, react),
        (MN("sp4", "k_oAttach"), CE, g.sel("oaLine", g.b("hisForceB", "hisForce"),
                                         "k_pushK", "k_stateK")),     # his move: pinned (test hook) or the AI's
        (MN("sp5", "k_reraise" + (" && !zBrkOn" if STAGED else "")), CE, "k_retractK"),
        (MN("sp6", "k_refuted"), CE, "f2"),
        (MN("sp7", f"k_intercept && n3 == 1{SC}"), CE, knocked),
        (MN("sp8", f"k_dismantle && n3 == 1{SC}"), CE, knocked),
        (MN("sp8b", "k_blocked"), CE, g.k("REACT_D01_BLOCK")),
        (MN("sp8c", "k_oDmg && c_whiff"), CE, g.k("REACT_D01_FOOLED")),
        (MN("sp9", "k_guardSaved"), AR, g.k("STATE_D01_ART_COVER")),
        (MN("sp10", "k_hachiku && n2 > n1"), SH, hkLine),
        (MN("sp11", "k_ronpa"), SH, g.k("STATE_D01_SHF_BREAK")),
        (MN("sp12", "k_reverseRonpa"), CE, g.k("BEAT_D01_REVERSE_1")),
        (MN("sp13", "k_lastCard && n2 == 1"), CE, "k_downK"),
        (MN("sp14", "k_lastStand && n3 == 0"), CE, g.k("BEAT_D01_LASTSTAND_FAIL_1")),
        (MN("sp15", "k_crossed && xG"), AR, g.k("BEAT_D01_GUILT_1")),
        (MN("sp16", "k_crossed && xA"), CE, g.k("BEAT_D01_ANGER_1")),
        (MN("sp17", "k_stall"), CE, g.k("REACT_D01_FOGGED")),       # §6.7 被打迷糊仗 (every 打迷糊仗)
        (MN("sp18", "k_broken && !d_shk"), SH, g.k("STATE_D01_SHF_SHAKEN")),   # E5: his first 破防 of the debate
    ] + (staged_speech(g, T, MN, SH) if STAGED else [])
    g.x("hasSpeechR" if STAGED else "hasSpeech", " || ".join(c[: -len("_t")] for c, _, _ in speech))
    who = ssel(g, "spWhoR" if STAGED else "spWho", [(c, w) for c, w, _ in speech], g.k(""))
    line = ssel(g, "spLineR" if STAGED else "spLine", [(c, ln) for c, _, ln in speech], g.k(""))
    if STAGED:      # a default line the round's claim scene replaces (d1suiRepl) is not played (ref lines._Staged.emit)
        g.tfind("spRpR", "d1suiRepl", "id", g.fmt("spRpI", "{a}:{b}:{c}", "zCSs", "zLaClaim", line))
        g.x("hasSpeech", "hasSpeechR && spRpR < 0")
        who = g.sel("spWho", T("spRpOn", "spRpR >= 0"), g.k(""), who)
        line = g.sel("spLine", "spRpOn_t", g.k(""), line)

    # system line: (condition, template key); its values latched with it
    g.tget("lcKind", "d1uiCard", "kind", g.tfind("lcRow", "d1uiCard", "id", "L_LastCard"))
    isS("lcPicked", "lcKind", "pickup")
    lc0 = g.sel("lcF0", T("lcZero", "L_Cracks == 0"), g.fmt("lcZ", "{a}", g.k(M.LAST_ZERO_C_DMG)),
                g.fmt("lcC", "{a} × {b}", g.k(M.LAST_PER_CRACK), "L_Cracks"))
    lcF = g.sel("lcF", g.b("lcPickedB", "lcPicked"),
                g.fmt("lcP", "{a} + {b}", lc0, g.k(M.LAST_PICKED_EXTRA)), lc0)
    # the multipliers with their names (UI_V2_F_*): base × 連擊 c [× 承接 1.2] [× 重提 0.5] [× 破竹 1.x] [× 破防 1.25]
    g.text("flC", g.k("UI_V2_F_COMBO"))
    parts = [g.fmt("fmA", "{a} × {b} {c}", "n4", "flC", "n5")]
    for i, (nk, nm, lk) in enumerate((("n6", "fmL", "UI_V2_F_FOLLOW"), ("n7", "fmR", "UI_V2_F_RESTATE"),
                                      ("n8", "fmH", "UI_V2_F_HACHIKU"), ("n9", "fmB", "UI_V2_F_GUARD"))):
        g.text(nm + "K", g.k(lk))
        parts.append(g.sel(nm, T(nm + "On", f"{nk} != 1"), g.fmt(nm + "T", " × {a} {b}", nm + "K", nk), g.k("")))
    formula = g.fmt("fmAll2", "{a}{b}", g.fmt("fmAll", "{a}{b}{c}{d}", *parts[:4]), parts[4])
    # Every line and every number in it comes from the round's records (d1Events, in order; one record of lookahead in
    # u1G) and the player's own command (act, the claim's sophistry as chosen), never from his tell: the tell is the
    # AI's decision, which a scripted round (d1OppAct) overrides. ch §12.0 names the line of each case.
    sysl = [(c, k) for c, k in ex_sy] + (staged_sys_first(g, T, MN) if STAGED else []) + [
        # the opening (S07 L004), a step of its own before round 1
        (MN("syIntro", "d_intro == 1"), "SCR_D01_S07_L004"),
        (MN("sy1", "k_pAttach"), "SYS_D01_ATTACH"),
        (MN("sy2", "k_oAttach && cardUnfav"), "SYS_D01_SLIP_NODMG"),
        (MN("sy3", "k_pDmg && c_argument && act == 4"), "SYS_D01_FOG_TAKE"),
        # both nodes landed: his 論證 follows his node (our link and its damage were played before)
        (MN("syClash", "k_pDmg && c_argument && d_pat"), "SYS_D01_CLASH"),
        (MN("sy4", "k_pDmg && c_exposed"), "SYS_D01_EXPOSED"),
        (MN("sy5", "k_pDmg && c_refuted"), "SYS_D01_REFUTED"),
        (MN("sy6", "k_pDmg && c_contradiction"), "SYS_D01_REDCRACK"),
        # 截斷 that whiffs: he rebutted (his own whiff follows), he sidestepped (his heal follows), or he spoke and the
        # claim does not cut it (his node follows; not when the cut was barred by last round's sidestep: no line)
        (MN("sy11", "k_pDmg && c_whiff && act == 2 && nx_oDmg"), "SYS_D01_BOTH_REBUT"),
        (MN("sy7", "k_pDmg && c_whiff && act == 2 && (nx_oHeal || nx_healVoid)"), "SYS_D01_CUT_EMPTY"),
        # E4: a cut barred by last round's sidestep (his node follows) has its own line, without numbers
        (MN("syCs", "k_pDmg && c_whiff && act == 2 && nx_oAttach && d_intBlk"), "SYS_D01_CUT_SEALED"),
        (MN("sy8", "k_pDmg && ((c_whiff && act == 2 && nx_oAttach && !d_intBlk) || c_bad_cut)"), "SYS_D01_MISS_WRONG"),
        # 拆台 that whiffs (its dismantle record follows): a fact hit by a 正論, or a link the claim does not break (E4:
        # a sophistry on a fact of another issue too, −5)
        (MN("syTpF", "k_pDmg && c_whiff && act == 3 && nx_dismantle && nxFact && !d_soph"), "SYS_D01_TOPPLE_MISS_FACT"),
        (MN("syTpW", "k_pDmg && c_whiff && act == 3 && nx_dismantle && (!nxFact || d_soph)"),
         "SYS_D01_TOPPLE_MISS_WRONG"),
        (MN("sy9", "k_pDmg && c_fact_miss"), "SYS_D01_MISS_FACT"),
        (MN("sy10", "k_pDmg && c_stalemate && act == 4"), "SYS_D01_FOG_STALL"),
        (MN("sy12", "k_pDmg && c_stall_repeat"), "SYS_D01_FOG_REPEAT"),
        (MN("sy13", "k_pDmg && c_dying"), "SYS_D01_DESPERATE_HIT"),
        # his last card hits: it ends the debate, or 困獸 voids his recovery (E4: NOHEAL, then CORNERED at the healVoid
        # record), or he recovers (his lastCard record follows, with his credibility)
        (MN("sy14", "k_pDmg && c_last_card && (outOver || nx_healVoid)"), "SYS_D01_LASTCARD_NOHEAL"),
        (MN("syCor", "k_healVoid && !outOver && modeN == 1"), "SYS_D01_LASTCARD_CORNERED"),
        (MN("syLcH", "k_pDmg && c_last_card && !outOver && nx_lastCard"), "SYS_D01_LASTCARD_HIT"),
        (MN("syLcR", "k_lastCardRemoved && !nx_lastCardRemoved"), "SYS_D01_LASTCARD_REMOVE"),
        (MN("sy15b", "k_oDmg && c_intercept && myClaimSoph"), "SYS_D01_CUT_SOPH"),
        (MN("sy15", f"k_oDmg && c_intercept && n1 > {M.INTERCEPT_DMG}"), "SYS_D01_CUT_PUSH"),
        (MN("sy16", "k_oDmg && c_intercept"), "SYS_D01_CUT_OK"),
        (MN("sy17", "k_oDmg && c_dismantle"), "SYS_D01_DISMANTLE"),
        # E4: he rebutted while she dismantled: his whiff (the dismantle's own result was told before)
        (MN("syOrm", "k_oDmg && c_whiff && act == 3"), "SYS_D01_OPP_REBUT_MISS"),
        # the cut's record: a keystone (論破 or an ordinary cut), a fact knocked down by sophistry
        (MN("syKb", "k_intercept && n3 == 1 && n4 == 1"), "SYS_D01_KEY_BREAK"),
        (MN("syKn", "k_intercept && n3 == 1 && k_keyK"), "@segKeyK" if STAGED else "SYS_D01_KEY_NORMAL"),
        (MN("syDf", "k_intercept && n3 == 1 && k_factK"), "SYS_D01_DENY_FACT"),
        (MN("syDfD", "k_dismantle && n3 == 1 && k_factK"), "SYS_D01_DENY_FACT"),     # E4: a sophistry 拆台 on a fact
        *([(MN("syDkS", "k_dismantle && n3 == 1 && k_keyK"), "@segTopK")] if STAGED else []),
        # his rebuttal baited by a first 打迷糊仗 (破防 and a clear tell next round): told at the stall record
        (MN("sy18", "k_stall && stVsRebut && n2 == 0"), "SYS_D01_FOOLED"),
        (MN("sy19", "k_oHeal"), "SYS_D01_STALL_HEAL"),
        (MN("sy20", "k_refuted && knownN"), "SYS_D01_NOW_KNOWN"),
        (MN("sy21", "k_blocked"), "SYS_D01_BLOCKED"),
        (MN("sy22", "k_guardSaved"), "SYS_D01_COVER"),
        (MN("sy23", "k_shisshu && n1 == 1"), "SYS_D01_BREACH_HINT"),
        (MN("sy24", "k_crossed"), "SYS_D01_PSYCH_CROSS"),
        (MN("sy25", "k_ronpa && !outOver"), "SCR_D01_S07_L005"),
        (MN("sy26", "k_reverseRonpa"), "SYS_D01_REVERSE"),
        (MN("sy27", "k_endgame && egZero && !outOver"), "SCR_D01_S07_L006"),
        (MN("sy28", "k_lastCard && n2 == 1"), "SYS_D01_CUT_WIN"),
        (MN("sy29", "k_lastStand && n3 == 1"), "SYS_D01_LASTSTAND_OK"),
        (MN("sy30", "k_lastStand && n3 == 0"), "SYS_D01_LASTSTAND_FAIL"),
        (MN("sy32", "k_over && rsLimit" + (" && !d_tmo" if STAGED else "")), "UI_V2_TIME_UP"),
        (MN("syZw", "k_over && ovSecZero"), "SYS_D01_ZERO_WIN"),
        # staged: the time limit's end has no line of its own (UI_V2_TIME_UP; its scene replaces it, L016 after it)
        (MN("sy33", "k_over && ovWin" + (" && !rsLimit" if STAGED else "")), "SYS_D01_WIN"),
        (MN("sy34", "k_over" + (" && !rsLimit" if STAGED else "")), "SCR_D01_S07_L016"),
        # the round's tail steps (after its last record; TAILS); staged: records follow a tail (the stage's end
        # and opening), so only a tail step itself (no record, not the playback's own step) is one
        *[(MN(f"syTl{i}", f"d_tail == {i}" + (" && tailStep" if STAGED else "")), key)
          for i, key in enumerate(TAILS, start=1)],
    ]
    g.x("hasSys", " || ".join(c[: -len("_t")] for c, _ in sysl))
    skey = ssel(g, "syKey", [(c, k[1:] if k.startswith("@") else g.k(k)) for c, k in sysl], g.k(""))
    # one step: both lines written together (a step without a spoken line clears it)
    showP = g.when("showG", parse, T("showOn", "hasSpeech || hasSys || (isMain && k_round)"))
    spP = syP = showP
    g.text("whoT", g.latch("whoL", who, spP))
    g.text("lineK", g.latch("lineL", line, spP))
    # BEAT_D01_REFUTED_3/4: {item} the picked-up evidence, {place} the hotspot where it lies (d1uiRefute)
    g.text("rfItemT", g.latch("rfItemL", "rfItemK", spP))
    g.text("rfPlaceT", g.latch("rfPlaceL", "rfPlaceK", spP))
    g.textf("lineT", pattern="lineK.text", item="rfItemT.text", place="rfPlaceT.text")
    # E6 (V1): blank until this debate's first playback step (the debate before left its last line here)
    frPb = fresh("frPb", showP)
    # the stage's scene rows write the same three lines (the line waits while a card plays)
    # staged: a scene row stays on the stage until the playback shows its next step: a state switched on the same
    # pulses as the latches (a map value would lag a tick behind them)
    if STAGED:
        g.node("zDispS", "state", initial="s0", states=["s0", "s1"],
               transitions=[{"from": "*", "on": "on", "to": "s1"}, {"from": "*", "on": "off", "to": "s0"}])
        g.edge(scShow, "zDispS.on")
        g.edge(showP, "zDispS.off")
        g.edge(rs, "zDispS.off")
        g.edge("frOnP.out", "zDispS.off")
    g.n("scOnN", g.cmp("scOnC", "zDispS.index" if STAGED else g.p("d_sc"), g.k(1)))
    g.text("swWhoT", sw["who"])
    g.text("swTextT", sw["text"])
    g.x("swMute", "d_sAt > 0")
    swLine = g.sel("swLine", "swMute_t", g.k(""), "swTextT.text")
    if STAGED:      # the excuse flags of the playback's own lines (§2.3; not in a noted / refused round)
        for i, f in enumerate(drama_data()["d1sSceneFlag"]):
            ids = [x for x in f["lines"].split("|") if x]
            for j, k in enumerate(ids):
                g.n(f"pbFl{i}_{j}", g.cmp(f"pbFl{i}_{j}C", "spLine", g.k(k)))
            if ids:
                cond = "(" + " || ".join(f"pbFl{i}_{j}" for j in range(len(ids))) + \
                    f") && L_Round > 0 && !d_held && dz_dF{i} == 0"
                g.edge(g.when(f"pbFl{i}G", showP, T(f"pbFl{i}", cond)),
                       g.eff(f"pbFl{i}E", "atrium.map.set", "usD", key=g.k(f"dF{i}"), value="L_Round"))
    if STAGED:      # {claim} of a scene row (drama.rows_of)
        g.text("swFillT", sw["fillKey"])
        swLine = g.sel("swLineF", T("swFillOn", "sw_fill == 1"),
                       g.textf("swLineFT", pattern="swTextT.text", claim="swFillT.text"), swLine)

    g.edge(g.sel("whoOutS", "scOnC", "swWhoT.text", g.sel("whoOut", frPb, g.k(""), "whoT.text")), f"{P}.speech_who")
    g.edge(g.sel("lineOutS", "scOnC", swLine, g.sel("lineOut", frPb, g.k(""), "lineT.text")), f"{P}.speech")
    # values: hp after (pDmg / oDmg n3, lastStand n4), damage n1 / n3, the values of oHeal, the gauge's name, ...
    # v2 demo 4.4: every credibility and damage number is shown the way the chapter's §12 tables write it: at most two
    # decimals (R2: round(x * 100) / 100; the framework prints the shortest form), never below 0
    # staged: whole numbers (rounded half up, never below 0), as its gauges (WN)
    RN = WN if STAGED else R2
    g.x("vHp", f"{RN('max(0, k_lastStand ? n4 : k_oAttach ? d_hpM : k_stall ? d_hpO : n3)')}")
    g.x("vPct", "round(gn5 / L_OppMax * 100)")
    g.x("vRmN", "d_rmN + 1")
    # E7: {n} of CHAIN_READY / NOBREAK (her chain), REV_READY (his), LASTCARD_REMOVE (the records); {issues}
    if STAGED:      # UI_V2_SEG_BREAK_SOME {n}: the final stage's links standing after the round (the recalled one too)
        g.put("vLinksF", "world.d1sLinksFinal")
        g.x("vN", "(k_stageOpen || k_recall) ? vLinksF : k_reverseRonpa ? ocN : (k_ronpa || k_pAttach) ? pcN : vRmN")
    else:
        g.x("vN", "k_reverseRonpa ? ocN : (k_ronpa || k_pAttach) ? pcN : vRmN")
    myIss = issues_text(g, T, "piss", "d1PChain", "d1uiClaim")
    opIss = issues_text(g, T, "oiss", "d1OChain", "d1uiCard")
    issues = g.sel("vIss", g.b("vIssB", "k_reverseRonpa"), opIss, myIss)
    g.x("vHpO", RN("max(0, k_pDmg && c_last_card ? gn5 : d_hpO)"))
    g.x("vDmg", RN("k_pAttach ? n3 : n1"))
    g.x("vN1", RN("max(0, n1)"))
    g.x("vN2", RN("max(0, n2)"))
    g.x("vPatD", RN("d_patD"))
    value = ssel(g, "vVal", [(g.cmp("xPC3", "f1", g.k("P")), g.k("UI_V2_GAUGE_PRESSURE")),
                             (g.cmp("xGC3", "f1", g.k("G")), g.k("UI_V2_GAUGE_GUILT"))], g.k("UI_V2_GAUGE_ANGER"))
    node = g.sel("vNode", g.b("vNodeB", "k_lastStand"), "f2Label", "tgtLabel")
    fact = g.sel("vFact", g.b("vFactB", "k_refuted"), g.fmt("vFactK", "{a}_FACT", "f2"), g.k(""))
    frm = g.sel("vFormula", g.b("vFrmB", "k_pDmg"), lcF, formula)
    lat = {nm: g.latch(nm + "L", src, syP) for nm, src in
           (("sk", skey), ("vHp", "vHp"), ("vDmg", "vDmg"), ("vHpB", "vN1"), ("vHpA", "vN2"), ("vC", "world.d1Cracks"),
            ("vDmgP", "vPatD"), ("vHpO", "vHpO"), ("vPct", "vPct"), ("vRmN", "vN"), ("vIss", issues),
            ("vValue", value), ("vNode", node), ("vClaim", "segClaimL" if STAGED else "scLabel"),
            ("vIssue", "f1IssueName"), ("vFact", fact),
            ("vFormula", frm))}
    g.text("skT", lat["sk"])
    lat["vPerson"] = g.latch("vPersonL", "rcPerson" if STAGED else "scPerson", syP)
    for nm in ("vValue", "vNode", "vClaim", "vIssue", "vFact", "vPerson"):
        g.text(nm + "T", lat[nm])
    sys_text = g.textf("sysF", pattern="skT.text", name="oppName.text", hp=lat["vHp"], dmg=lat["vDmg"],
                       hp_before=lat["vHpB"], hp_after=lat["vHpA"], hp_p=lat["vHp"], c=lat["vC"],
                       value="vValueT.text", node="vNodeT.text", claim="vClaimT.text", issue="vIssueT.text",
                       fact="vFactT.text", formula=lat["vFormula"], dmg_p=lat["vDmgP"], hp_o=lat["vHpO"],
                       dmg_o=lat["vDmg"], pct=lat["vPct"], n=lat["vRmN"], person="vPersonT.text",
                       issues=lat["vIss"])
    g.edge(g.sel("sysOutS", "scOnC", g.k(""), g.sel("sysOut", frPb, g.k(""), sys_text)), f"{P}.sys_line")
    g.counter("lineSeq", initial=0)
    g.edge(showP, "lineSeq.increment")
    g.edge(scLineP, "lineSeq.increment")
    if scCardLine:
        g.edge(scCardLine, "lineSeq.increment")
    g.edge("lineSeq.value", f"{P}.line_seq")
    debate_stage(g, T, sets, sw, who, line, showP, rs, frPb, scShow)

    # numbers: the gauges follow the records (after values); floats
    pdP = g.when("pdG", parse, MN("pdOn", "k_pDmg"))
    setn(pdP, "hpM", "n3")
    # staged: whole numbers (WN), as the system lines: the damage float is its {dmg}, the heal float the change of
    # the whole numbers its line shows ({hp_before} -> {hp_after})
    g.x("fN1", RN("n1"))
    fm = g.latch("fmL2", g.fmt("fmDmg", "−{a}", "fN1"), pdP)
    odP = g.when("odG", parse, MN("odOn", "k_oDmg"))
    setn(odP, "hpO", "n3")
    hlP = g.when("hlG", parse, MN("hlOn", "k_oHeal"))
    setn(hlP, "hpO", "n2")
    heal = f"{WN('n2')} - {WN('n1')}" if STAGED else R2("n2 - n1")
    fo = ssel(g, "foSel", [(g.b("foHeal", "k_oHeal"), g.fmt("foH", "+{a}", g.x("healAmt", heal)))],
              g.fmt("foD", "−{a}", "fN1"))
    foL = g.latch("foL", fo, g.merge("foM", odP, hlP))
    # E6 (V1): no float of the debate before
    g.edge(g.sel("foOut", fresh("frFo", "foM.out"), g.k(""), foL), f"{P}.float_opp")
    g.edge(g.sel("fmOut", fresh("frFm", pdP), g.k(""), fm), f"{P}.float_me")
    g.counter("foSeq", initial=0)
    g.edge(g.merge("foM2", odP, hlP), "foSeq.increment")
    g.edge("foSeq.value", f"{P}.float_opp_seq")
    g.counter("fmSeq", initial=0)
    g.edge(pdP, "fmSeq.increment")
    g.edge("fmSeq.value", f"{P}.float_me_seq")
    setn(g.when("gsG", parse, MN("gsOn", "k_guardSaved")), "hpM", "n1")
    setn(g.when("lsG", parse, MN("lsOn", "k_lastStand && n3 == 1")), "hpM", "n4")
    setn(g.when("lcHG", parse, MN("lcHOn", "k_lastCard && n2 == 0 && n3 == 0")), "hpO", "n5")
    # 論破 / entering the endgame: his credibility is what the engine says after the round (1 and locked; 0 when the
    # debate is over), not the argument record's raw value before the lock (v2 demo 4.4)
    setn(g.when("lockHG", parse, MN("lockHOn", "k_ronpa || k_endgame")), "hpO", "world.d1OppHp")
    patP = g.when("patOnG", parse, MN("patOn", "k_pAttach"))
    setn(patP, "pat", g.k(1))
    setn(patP, "patD", "n3")
    setn(g.when("intBG", parse, MN("intBOn", "k_intercept")), "intBlk", "n5")
    setn(g.when("rmG", parse, MN("rmOn", "k_lastCardRemoved")), "rmN", "vRmN")
    setn(g.when("patOffG", parse, MN("patOff", "k_round")), "pat", g.k(0))
    # 論破: his chain shatters
    g.counter("shatSeq", initial=0)
    g.edge(g.when("shatG", parse, MN("shatOn", "k_ronpa")), "shatSeq.increment")
    g.edge("shatSeq.value", f"{P}.shatter_seq")

    # cut-ins (ui#cutin, same ids as v1; 動搖 now on 破防, ch §13): one big or one stamp per record
    bigs = [(MN("bg1", "k_ronpa"), "CUT_RONPA"), (MN("bg2", "k_reverseRonpa"), "CUT_REVERSE"),
            (MN("bg3", "k_hachiku && n2 >= 3 && n1 < 3"), "CUT_HACHIKU3"), (MN("bg4", "k_shisshu && n1 == 1"), "CUT_SHISSHU"),
            (MN("bg5", "k_crossed && xP"), "CUT_KONJU"), (MN("bg6", "k_broken"), "CUT_SHAKEN")]
    # stamps (ruling c): the UI_V2_STAMP_* words on a text seal; his side top right (V2_TR), ours bottom left (V2_BL)
    # E7: the endgame cut that lands is a 截 too (ch §12.1 R9 【印：截】)
    stamps = [(MN("sm1", "k_intercept && n3 == 1"), "CUT", "TR"), (MN("sm2", "k_intercept"), "WHIFF", "BL"),
              (MN("sm9", "k_lastCard && n2 == 1"), "CUT", "TR"),
              (MN("sm3", "k_dismantle && n3 == 1"), "TOPPLE", "TR"), (MN("sm4", "k_dismantle"), "WHIFF", "BL"),
              (MN("sm5", "k_oAttach && d_pat"), "CLASH", "TR"), (MN("sm6", "k_guardSaved"), "COVER", "BL"),
              (MN("sm7", "k_oDmg && c_whiff"), "BAITED", "BL"), (MN("sm8", "k_pDmg && (c_exposed || c_refuted || c_last_card) && L_PCombo > 0"), "COMBO_BREAK", "BL")]
    g.x("hasBig", " || ".join(f"bg{i}" for i in range(1, len(bigs) + 1)))
    g.x("hasStamp", "!hasBig && (" + " || ".join(f"sm{i}" for i in range(1, len(stamps) + 1)) + ")")
    bid = ssel(g, "bigId", [(c, g.k(k)) for c, k in bigs], g.k(""))
    sid = ssel(g, "stampId", [(c, g.k("V2_" + side)) for c, _, side in stamps], g.k(""))
    skey = ssel(g, "stampKey", [(c, g.k("UI_V2_STAMP_" + w)) for c, w, _ in stamps], g.k(""))
    bigP = g.when("bigG", parse, "hasBig_t")
    stP = g.when("stG2", parse, "hasStamp_t")
    g.edge(g.latch("bigL", bid, bigP), "ui#cutin.big")
    g.counter("bigSeq", initial=0)
    g.edge(bigP, "bigSeq.increment")
    g.edge(g.x("bigSeqOut", f"bigSeq == 0 ? 0 : bigSeq + {SEQ_BASE}"), "ui#cutin.big_seq")
    g.edge(g.latch("stL", sid, stP), "ui#cutin.stamp")
    g.edge(g.text("stTxt", g.latch("stKL", skey, stP)), "ui#cutin.stamp_text")
    g.counter("stSeq", initial=0)
    g.edge(stP, "stSeq.increment")
    g.edge(g.x("stSeqOut", f"stSeq == 0 ? 0 : stSeq + {SEQ_BASE}"), "ui#cutin.stamp_seq")
    # the stage prototype: the successful intercept's 截 seal (sm1, the endgame's sm9) also bursts speed lines and a
    # white flash in ui#cutin (cut_fx_seq) and pushes Cedric's figure in and back (d1debate opp_push_seq), on the
    # seal's own pulse: nothing waits longer
    g.counter("cutFxSeq", initial=0)
    g.edge(g.when("cutFxG", stP, T("cutFxOk", "sm1 || sm9")), "cutFxSeq.increment")
    if STAGED:
        g.edge(g.x("cutFxSeqOut", f"cutFxSeq == 0 ? 0 : cutFxSeq + {SEQ_BASE}"), "ui#cutin.cut_fx_seq")
    else:
        g.edge("cutFxSeq.value", "ui#cutin.cut_fx_seq")
    g.edge("cutFxSeq.value", f"{P}.opp_push_seq")
    # the translation line under a big word (English, when cut-in subtitles are on); the text seals need none
    subKey = g.latch("subKeyL", g.fmt("subKey", "{a}_SUB", bid), bigP)
    g.text("subT", subKey)
    g.textf("subF", pattern="subT.text", n=g.latch("subNL", "n2", bigP))
    g.n("subLangN", langEn)
    g.n("subOnN", "world.cutinSub")
    g.edge(g.sel("subOut", T("subOn", "subLangN && subOnN"), "subF.text", g.k("")), "ui#cutin.subtitle")

    # the dwell before the next record
    g.x("dwell", "!isMain ? (hasSpeech ? 3 : 2) : k_ronpa ? 5 : hasBig ? 4 : hasSpeech ? 3 : hasSys ? 2 : "
                 "(k_pDmg || k_oDmg || k_oHeal) ? 1 : 0")
    # the first clash's beat: done from the next record on (clsP, read at the next fetch)
    setn(g.when("clsPG", parse, MN("clsPOn", "clashRec && !d_clsh")), "clsP", g.k(1))
    # E5: the once-per-debate lines, done from the next record on (hkP / shkP, read at the next fetch); the tail steps'
    # own (psych note, private matter) right away: the next tail step looks only further on
    setn(g.when("hkPG", parse, MN("hkPOn", "k_hachiku && n2 > n1 && !d_hkA")), "hkP", g.k(1))
    setn(g.when("shkPG", parse, MN("shkPOn", "k_broken && !d_shk")), "shkP", g.k(1))
    setn(g.when("nbPG", parse, MN("nbPOn", "k_pAttach && nbNow && !d_nb")), "nbP", g.k(1))      # E7
    # E8: the cut opener played (read on the next tick; the step's line was latched with the old count)
    coP = g.when("coPG", parse, "xCoS_t")
    setn(g.when("coKG", coP, "coKeyOn_t"), "coK", g.k(1))
    setn(g.when("coNG", coP, T("coNOn", "!coKeyOn")), "co", g.x("coNext", "d_co + 1"))
    setn(g.when("psnG", parse, MN("psnOn", "d_tail == 2" + (" && tailStep" if STAGED else ""))), "psn", g.k(1))
    g.edge(g.when("pvG", parse, MN("pvOn", "d_tail == 3" + (" && tailStep" if STAGED else ""))),
           g.eff("pvSet", "atrium.map.set", "u1Pv", key="s_claim", value=g.k(True)))
    setn(g.when("gsvG", parse, MN("gsvOn", "k_guardSaved")), "gsv", g.k(1))
    # ---- music (staging bgm_cues_d01.csv README): BGM07 at the start (S07 L004's cut), BGM08 when he first drops to
    # half or is first in 破防, BGM09 on 論破 and through the endgame, BGM10 on a Reverse Break (back to BGM09 when her
    # last card succeeds); silence from S07 L007 (he gives up) and on a loss (L016), until the lines after the debate
    setn(g.when("m8G", parse, MN("m8C", "(k_oDmg && n3 <= L_OppMax / 2) || k_broken")), "m8", g.k(1))
    setn(g.when("m9G", parse, MN("m9C", "k_ronpa || k_endgame")), "m9", g.k(1))
    setn(g.when("m10G", parse, MN("m10C", "k_reverseRonpa")), "m10", g.k(1))
    setn(g.when("m10bG", parse, MN("m10bC", "k_lastStand && n3 == 1")), "m10", g.k(0))
    setn(g.when("hushG", parse, T("hushC", "xL7S || (isMain && k_over && !ovWin)")), "hush", g.k(1))
    mom = ssel(g, "bgmMomD1", [(g.b("bmOffD1", g.x("bmOffD1N", "!isDebKN")), g.k("")),
                                (g.b("bmHush", g.p("d_hush")), g.k("hush")),
                                (g.b("bmRevD1", g.x("bmRevD1N", "d_m10 == 1")), g.k("reverse")),
                                (g.b("bmBrkD1", g.p("d_m9")), g.k("break")),
                                (g.b("bm8D1", g.p("d_m8")), g.k("debate2"))], g.k("d1open"))
    # staged: the same moments on its own signal (music reads it on a d1sdebate step)
    g.edge(mom, "world.bgmD1s" if STAGED else "world.bgmD1")
    g.lookup("dwellS", DWELL, "dwell")
    setn(parse, "pbAt", g.x("pbAtN", "now + dwellS"))
    # a step with text stays until the player advances (its cut-in or stamp plays meanwhile and changes nothing);
    # DWELL is then only the pace of the steps without text (numbers only, nothing)
    g.n("txtSpN", g.cmp("txtSpC", "spLine", g.k(""), "ne"))
    g.n("txtSyN", g.cmp("txtSyC", "syKey", g.k(""), "ne"))
    setn(parse, "wt", g.x("hasText", "txtSpN || txtSyN"))
    # the advance mark (▶): only while the playback, or the scene player on a row, waits for the player; the board shows
    # it in the dialogue box, or at the end of the caption band when the step has only a system line. An operation
    # card has its own mark.
    if STAGED:      # the recalled claim's line (zL) is a scene-run step without a row
        g.x("stWait", "(d_ph == 2 && d_pb == 3 && d_wt == 1) || "
                      "(d_sc == 1 && (d_sr >= 0 || d_zL == 1) && d_sAt == 0 && d_sNx == 0 && d_sShow == 0)")
    else:
        g.x("stWait", "(d_ph == 2 && d_pb == 3 && d_wt == 1) || "
                      "(d_sc == 1 && d_sOp == 0 && d_sr >= 0 && d_sAt == 0 && d_sNx == 0 && d_sShow == 0)")
    g.edge("stWait_t", f"{P}.st_wait")

    # ---- the ports
    g.x("phOut", "d_ph == 2 ? 1 : d_ph == 3 ? 2 : 0")
    g.edge("phOut", f"{P}.phase")
    g.edge("modeN", f"{P}.mode")
    g.edge("act", f"{P}.act")
    # the stage's scene rows: the masthead names the showcase instead of the round
    if STAGED:      # 16.14 (design 771a88e): the staged masthead shows no round count (the result keeps its line)
        pass
    else:
        g.edge(g.sel("roundOut", "scOnC", g.text("stChapT", g.k(STAGE_TITLE)),
                     g.textf("roundT", key="UI_V2_ROUND", n="L_Round", max="L_RoundLimit")), f"{P}.round_text")
    g.edge("oppName.text", f"{P}.opp_name")
    g.edge(g.textf("credOpp", key="UI_V2_CRED_OPP", name="oppName.text"), f"{P}.opp_cred")
    g.edge(g.textf("ocTitle", key="UI_V2_CHAIN_OPP", name="oppName.text"), f"{P}.ochain_title")
    # staged: the gauges show whole numbers (rounded half up, never below 0); the system lines keep two decimals
    g.edge(g.x("hpMeOut", "max(0, round(d_hpM))" if STAGED else R2("max(0, d_hpM)")), f"{P}.hp_me")
    g.edge(g.x("hpOppOut", "max(0, round(d_hpO))" if STAGED else R2("max(0, d_hpO)")), f"{P}.hp_opp")
    g.edge("L_PlayerMax", f"{P}.hp_me_max")
    g.edge("L_OppMax", f"{P}.hp_opp_max")
    # psych bands (no numbers, ch §13): 0 平常, 1 浮動 (threshold - FLOAT_BAND and up), 2 失常 (over the threshold)
    bands = []
    for v in ("P", "G", "A"):
        g.x(f"band{v}", f"L_Over{v} ? 2 : L_Psych{v} >= L_Thresh{v} - {M.FLOAT_BAND} ? 1 : 0")
        g.edge(f"band{v}", f"{P}.band_{v.lower()}")
        bands.append(f"band{v}")
    # Cedric's face: guilt > angry > cornered > uneasy > composed (G over, A over, P over, any band wavering)
    g.x("face", "L_OverG ? 4 : L_OverA ? 3 : L_OverP ? 2 : (bandP + bandG + bandA > 0 || L_Broken) ? 1 : 0")
    if STAGED:      # the recalled claim's line (zL) has no row: his face as the round has it
        g.edge(g.sel("faceOut", T("faceScOn", "scOnN && !zLN"), sw["face"], "face"), f"{P}.face")
    else:
        g.edge(g.sel("faceOut", "scOnC", sw["face"], "face"), f"{P}.face")
    g.edge(g.textf("comboT", key="UI_V2_COMBO", n="L_PCombo"), f"{P}.combo_text")
    g.edge("L_Hachiku", f"{P}.hachiku")
    g.edge(g.textf("hachikuT", key="UI_STATE_HACHIKU", n="L_Hachiku"), f"{P}.hachiku_text")
    g.x("guardDown", "L_Broken && modeN == 0")
    g.edge("guardDown_t", f"{P}.guard_down")
    g.edge(g.b("shisB", "L_Shisshu"), f"{P}.shisshu")
    # E6 (V1): the chains are the debate before's until round 1 is shown
    g.x("pcNv", "frRN ? 0 : pcN")
    g.x("issNv", "frRN ? 0 : issN")
    g.edge(g.textf("ronpaT", key="UI_V2_RONPA_PROGRESS", n="pcNv", need=g.k(CH.ronpa_len), m="issNv"),
           f"{P}.ronpa_text")
    g.x("ronpaShow", "0" if STAGED else "modeN == 0")     # staged: no chain-length progress (§16.7)
    g.edge("ronpaShow_t", f"{P}.show_ronpa")
    # "this round can break him" (ruling d): his guard is down and one more link reaches the length; the chain covers
    # 2 issues already, or 1 and a linkable claim of another issue is in the picker
    oth = []
    for k in ISSUE.values():
        key = f"ISSUE_D01_{k}_SHORT"
        g.n(f"lk{k}", g.mhas(f"lk{k}H", "u1LkIss", g.k(key)))
        g.n(f"in{k}", g.mhas(f"in{k}H", "u1Iss", g.k(key)))
        oth.append(f"(lk{k} && !in{k})")
    g.x("ronpaBase", f"L_Broken && modeN == 0 && pcN >= {CH.ronpa_len - 1}")
    g.x("ronpaTwo", f"ronpaBase && issN >= {CH.ronpa_issues}")
    g.x("ronpaReady", f"ronpaTwo || (ronpaBase && issN == {CH.ronpa_issues - 1} && ({' || '.join(oth)}))")
    if STAGED:      # the banner by §16.7: staged_ports (ronpa_ready)
        g.edge(g.text("ronpaRT", g.k("UI_V2_RONPA_READY")), f"{P}.ronpa_ready_text")
    else:
        g.edge("ronpaReady_t", f"{P}.ronpa_ready")
        g.edge(g.text("ronpaRT", g.sel("ronpaRK", "ronpaTwo_t", g.k("UI_V2_RONPA_READY"),
                                        g.k("UI_V2_RONPA_READY_ISSUE"))), f"{P}.ronpa_ready_text")
    # the tell (laststand: none)
    g.x("tellOn", "(modeN == 0 || modeN == 1) && !frRN")     # E6: none before round 1 is shown
    g.edge("tellOn_t", f"{P}.tell_on")
    g.n("tellClearN", g.cmp("tellClearC", "L_TellClarity", g.k("clear")))
    g.edge("tellClearC.out", f"{P}.tell_clear")
    # heading: a vague tell with a card shows the card he would say if he speaks (00_core_rules §15〔M2〕)
    g.n("tcHasN", g.cmp("tcHasC", "L_TellCard", g.k(""), op="ne"))
    g.x("tellIfs", "!tellClearN && tcHasN")
    g.edge(g.text("tellHeadT", g.sel("tellHeadK", "tellIfs_t", g.k("UI_V2_TELL_IF_SPEAKS"), g.k("UI_V2_TELL_HEAD"))),
           f"{P}.tell_head")
    for nm, sig in (("ta", "L_TellShown1"), ("tb", "L_TellShown2")):
        g.tget(nm + "Code", "d1Code", "code", g.tfind(nm + "Row", "d1Code", "id", sig), "number")
        g.x(nm, f"{nm}Row >= 0 ? {nm}Code : -1")
    g.edge("ta", f"{P}.tell_a")
    g.edge(g.x("tbOut", "tellClearN ? -1 : tb"), f"{P}.tell_b")
    g.n("starA", g.cmp("starAC", "L_TellStar", "L_TellShown1"))
    g.n("starB", g.cmp("starBC", "L_TellStar", "L_TellShown2"))
    g.n("starNone", g.cmp("starNoneC", "L_TellStar", g.k("")))
    g.edge(g.x("starOut", "starNone ? -1 : starA ? 0 : starB ? 1 : -1"), f"{P}.tell_star")
    trow = g.tfind("tcRow", "d1uiCard", "id", "L_TellCard")
    g.tget("tcLabel", "d1uiCard", "label", trow)
    g.tget("tcTell", "d1uiCard", "tell", trow)
    g.edge(g.b("tPartB", "L_TellPartial"), f"{P}.tell_partial")
    g.text("tcText", g.sel("tcKey", g.b("tPartB2", "L_TellPartial"), "tcTell", "tcLabel"))
    g.edge("tcText.text", f"{P}.tell_card")
    # the gesture of a clear tell (TELL_D01_GESTURE_<action>); a vague tell shows none (design question)
    gest = g.lookup("gestK", ["TELL_D01_GESTURE_ASSERT", "TELL_D01_GESTURE_PUSH", "TELL_D01_GESTURE_REBUT",
                              "TELL_D01_GESTURE_STALL", ""], g.x("gestI", "clamp(ta, 0, 4)"))
    g.text("gestT", g.sel("gestSel", T("gestOn", "tellClearN && modeN == 0 && ta >= 0"), gest, g.k("")))
    g.edge("gestT.text", f"{P}.tell_gesture")
    g.edge(g.b("dyingB", "L_Dying"), f"{P}.dying")
    # The tell's lines (ref lines.tell_lines, v2 demo E5; ch §11 「亞瑟提示的時機」): on a clear tell (not the endgame) his
    # own tell line TELL_D01_<action>_n (that action's lines in turn: u1 tc<code> counts them); then Arthur's hint, the
    # first that holds and is not spent (a spent one falls through): 9 his last card (every time), 5 a half sentence
    # (every time), 6 the keystone, 8 a lie no claim of this round's picker that shows as 正論 can cut (d1uiBreak), 7 a
    # favourable fact, 1-4 the action on a clear tell (once per debate each: u1 h<index>); in the endgame the P05 beat
    # before it and the dying gasp's S07 L010 (his) after it. Up to two lines (hint, hint2), none in the §7.5 round.
    g.tget("tcKeyN", "d1uiCard", "key", "tcRow", "number")
    g.tget("tcLieN", "d1uiCard", "lie", "tcRow", "number")
    g.tget("tcFavN", "d1uiCard", "fav", "tcRow", "number")
    for i in (1, 2, 3, 4, 6, 7, 8):
        g.mget(f"hU{i}", "u1", g.k(f"h{i}"))
    g.x("hIdx", "modeN == 2 ? 0 : modeN == 1 ? 9 : L_TellPartial ? 5 : (tcHasN && tcKeyN && !hU6) ? 6"
                " : (tcHasN && tcLieN && !d_cutOk && !hU8) ? 8 : (tcHasN && tcFavN && !hU7) ? 7"
                " : (tellClearN && ta >= 0 && ta <= 3 && !(ta == 0 ? hU1 : ta == 1 ? hU2 : ta == 2 ? hU3 : hU4))"
                " ? ta + 1 : 0")
    hKey = g.lookup("hKey", HINTS, "hIdx")
    hFlag = g.fmt("hFlag", "h{a}", "hIdx")
    # his tell line: flat key list by tell code (each code's lines in turn)
    keys = F.string_keys()
    own, base, cnt = [], [], []
    for w in TELL_WORDS:
        ks = []
        while f"TELL_D01_{w}_{len(ks) + 1}" in keys:
            ks.append(f"TELL_D01_{w}_{len(ks) + 1}")
        base.append(len(own) + 1)
        cnt.append(len(ks))
        own += ks
    g.mget("tcN", "u1", g.fmt("tcNKey", "tc{a}", "ta"))
    g.x("ownOn", f"tellClearN && modeN == 0 && ta >= 0 && ta <= 3")
    g.x("ownCnt", " : ".join(f"ta == {i} ? {c}" for i, c in enumerate(cnt)) + " : 0")
    g.x("ownBase", " : ".join(f"ta == {i} ? {b}" for i, b in enumerate(base)) + " : 0")
    g.x("ownIdx", "ownOn && ownCnt > 0 ? ownBase + (tcN - ownCnt * floor(tcN / ownCnt)) : 0")
    ownKey = g.lookup("ownKey", [""] + own, "ownIdx")
    # the two lines: normal round: his line, Arthur's; endgame: P05 beat + hint, hint + L010 (dying), or the hint
    g.x("t1Kind", "ownIdx > 0 ? 1 : (modeN == 1 && lcP05) ? 2 : hIdx > 0 ? 3 : 0")
    g.x("t2Kind", "ownIdx > 0 ? (hIdx > 0 ? 3 : 0) : (modeN == 1 && lcP05) ? 3 : (modeN == 1 && L_Dying) ? 4 : 0")
    kinds_k = [g.k(""), ownKey, g.k("BEAT_D01_LASTCARD_1"), hKey, g.k("SCR_D01_S07_L010")]
    kinds_w = ["", "SPK_D01_CEDRIC", "SPK_ARTHUR", "SPK_ARTHUR", "SPK_D01_CEDRIC"]
    for n in (1, 2):
        kk = ssel(g, f"t{n}Key", [(T(f"t{n}K{i}", f"t{n}Kind == {i}"), kinds_k[i]) for i in range(1, 5)], g.k(""))
        sets(r2T, "hintK" if n == 1 else "hint2K", kk)
        sets(r2T, "hintW" if n == 1 else "hint2W", g.lookup(f"t{n}Who", kinds_w, f"t{n}Kind"))
    # mark the hint used (the every-time ones too: harmless) and count his line
    g.edge(g.when("hintG", r2T, T("hintOn", "hIdx > 0")), g.eff("hMark", "atrium.map.set", "u1", key=hFlag,
                                                               value=g.k(1)))
    g.edge(g.when("ownG", r2T, T("ownOnG", "ownIdx > 0")),
           g.eff("ownCount", "atrium.map.set", "u1", key="tcNKey", value=g.x("tcNext", "tcN + 1")))
    for nm, src, port in (("hintT", "s_hintK", "hint"), ("hintWT", "s_hintW", "hint_who"),
                          ("hint2T", "s_hint2K", "hint2"), ("hint2WT", "s_hint2W", "hint2_who")):
        t = g.text(nm, src)
        if not STAGED:      # staged: with Arthur's advice when asked (staged_ports)
            g.edge(t, f"{P}.{port}")
    g.edge(g.textf("dyingT", key="UI_V2_DEATH_THROE", n=g.k(M.DYING_DMG)), f"{P}.dying_text")
    # the choice
    g.edge(g.b("canDisB", g.x("canDis", "ocN > 0 && !frRN")), f"{P}.can_dismantle")
    g.edge("guardOk_t", f"{P}.guard_ok")
    g.x("guardArmed", "d_armed && modeN == 0")
    g.edge("guardArmed_t", f"{P}.guard_armed")
    g.x("guardLeft", "modeN == 0 && !L_GuardUsed")
    g.edge("guardLeft_t", f"{P}.guard_left")
    g.edge("canLock_t", f"{P}.can_lock")
    g.text("selClaimT", g.sel("selClaimK", "needClaim_t", "scLabel", g.k("")))
    g.edge("selClaimT.text", f"{P}.sel_claim_text")
    g.text("selTgtT", g.sel("selTgtK", T("selTgtOn", "act == 3 || act == 7"), "tgtLabel", g.k("")))
    g.edge("selTgtT.text", f"{P}.sel_target_text")
    g.x("needTgtOut", "act == 3 && !hasTgtN")
    g.edge("needTgtOut_t", f"{P}.need_target")
    g.x("pickOn", "needClaim && d_ph == 1")
    g.edge("pickOn_t", f"{P}.picker_on")
    e8_ports(g, T)
    if STAGED:
        staged_ports(g, T, setn, sets)
    return g


def debate_stage(g: Graph, T, sets, sw: dict, who: str, line: str, showP: str, rs: str, frPb: str,
                 scShow: str) -> None:
    """The stage (docs/flows.md §4.12 stage; ui-contracts d1debate stage): who stands where, who is lit, the light and
    the one-shots. A scene row (d1Stage, the scene player) says all of it; in the debate's playback Sherefox stands
    left and Cedric right, a bystander who speaks comes into the centre (u1S cen, until the next round is shown), the
    speaker is lit, and a line with a row in d1StageLine (source/staging/d1_debate_staging.csv) adds its centre
    figure, light and one-shots on that step. The playback's order and dwell are not touched."""
    # the bystander of this step: the override's centre figure, else the speaker's figure (BYSTANDERS)
    ovRow = g.tfind("ovRow", "d1StageLine", "key", line)
    g.tget("ovCen", "d1StageLine", "center", ovRow)
    for col in ("spot", "grade", "zoom", "flash", "shake", "speed"):
        g.tget(f"ovT_{col}", "d1StageLine", col, ovRow, "number")
        g.x(f"ov_{col}", f"ovRow >= 0 ? ovT_{col} : 0")
    g.n("ovCenN", g.cmp("ovCenC", "ovCen", g.k(""), "ne"))
    figW = ssel(g, "stFigW", [(g.cmp(f"stFw{i}", who, g.k(k)), g.k(f)) for i, (k, f) in enumerate(BYSTANDERS.items())],
                g.k(""))
    g.n("figWN", g.cmp("figWC", figW, g.k(""), "ne"))
    cenNew = g.sel("cenNew", "ovCenC", "ovCen", figW)
    sets(g.when("cenG", showP, T("cenOk", "ovRow >= 0 && ovCenN || figWN")), "cen", cenNew)
    sets(rs, "cen", g.k(""))
    # who is lit: Sherefox 1, Cedric 3, the bystander 2; nobody (0) on a system line or a line without a name plate
    g.n("fSh", g.cmp("fShC", who, g.k(SH)))
    g.n("fCe", g.cmp("fCeC", who, g.k(CE)))
    g.n("whoNoneN", g.cmp("whoNoneC", who, g.k("")))
    g.n("lineSomeN", g.cmp("lineSomeC", line, g.k(""), "ne"))
    g.x("stFocusV", "fSh ? 1 : fCe ? 3 : figWN ? 2 : 0")
    g.x("stStyleV", "whoNoneN && lineSomeN ? 1 : 0")
    lat = {nm: g.latch(f"stL_{nm}", src, showP) for nm, src in
           (("focus", "stFocusV"), ("style", "stStyleV"), ("spot", "ov_spot"), ("grade", "ov_grade"),
            ("zoom", "ov_zoom"))}
    scOn = "scOnC"
    slots = {"l": g.sel("stLOut", scOn, sw["slot_l"], g.k("sherefox")), "c": g.sel("stCOut", scOn, sw["slot_c"], "s_cen"),
             "r": g.sel("stROut", scOn, sw["slot_r"], g.k("cedric"))}
    for x, val in slots.items():
        g.edge(val, f"{P}.st_{x}")
        # a figure leaving the slot fades out: on a change, the figure before it (the latch still holds it when the
        # first edge samples it) goes to st_<x>_out and its counter plays the fade
        g.node(f"st{x}Chg", "filter", op="deadband", threshold=0)
        g.edge(val, f"st{x}Chg.in")
        g.node(f"st{x}Was", "filter", op="sample")
        g.node(f"st{x}Prev", "filter", op="sample")
        g.edge(f"st{x}Prev.out", f"st{x}Was.in")
        g.edge(val, f"st{x}Prev.in")
        g.edge(f"st{x}Chg.passed", f"st{x}Was.trigger")
        g.edge(f"st{x}Chg.passed", f"st{x}Prev.trigger")
        g.put(f"st{x}WasV", f"st{x}Was.out")
        g.n(f"st{x}WasN", g.cmp(f"st{x}WasC", f"st{x}Was.out", g.k(""), "ne"))
        g.edge(f"st{x}Was.out", f"{P}.st_{x}_out")
        g.counter(f"st{x}OutSeq", initial=0)
        g.edge(g.when(f"st{x}OutG", f"st{x}Chg.passed", T(f"st{x}OutOk", f"st{x}WasN")), f"st{x}OutSeq.increment")
        g.edge(f"st{x}OutSeq.value", f"{P}.st_{x}_out_seq")
    for nm in ("focus", "style", "spot", "grade", "zoom"):
        # E6 (V1) like the playback line: nothing of the debate before until this debate's first playback step
        g.edge(g.sel(f"st{nm}Out", scOn, sw[nm], g.sel(f"st{nm}Db", frPb, g.k(0), lat[nm])), f"{P}.st_{nm}")
    if STAGED:      # the entry exchange (before the debate): both credibilities hidden too
        g.x("stSceneOut", f"d_seq >= 1 && d_seq < {SEQ_OPEN}")
        g.edge("stSceneOut_t", f"{P}.stage_scene")
    else:
        g.edge("scOnC", f"{P}.stage_scene")
    # the one-shots: a counter each (the UI plays on a change); a scene row's when it shows, an override's on its step
    for nm in ("flash", "shake", "speed"):
        g.counter(f"st{nm}Seq", initial=0)
        g.edge(g.when(f"st{nm}Sc", scShow, T(f"st{nm}ScOk", f"sw_{nm} == 1")), f"st{nm}Seq.increment")
        g.edge(g.when(f"st{nm}Db", showP, T(f"st{nm}DbOk", f"ov_{nm} == 1")), f"st{nm}Seq.increment")
        g.edge(f"st{nm}Seq.value", f"{P}.st_{nm}_seq")
    # the act title card (ui#cutin card / card_no / card_title / card_seq): a scene row with fx card (the showcase's
    # d1Stage only: the staged debate has no title cards since 16.14)
    if STAGED:
        return
    cardP = g.when("stCardG", scShow, T("stCardOk", "sw_card == 1"))
    g.edge(g.text("stCardNoT", g.latch("stCardNoL", sw["cardNo"], cardP)), "ui#cutin.card_no")
    g.edge(g.text("stCardTiT", g.latch("stCardTiL", sw["cardTitle"], cardP)), "ui#cutin.card_title")
    g.counter("stCardSeq", initial=0)
    g.edge(cardP, "stCardSeq.increment")
    g.edge("stCardSeq.value", "ui#cutin.card_seq")


def e8_ports(g: Graph, T) -> None:
    """v2 demo E8 (design rulings): the damage preview and the red crack's cost on the confirm row, the one-line
    description (_DESC) of what the pointer is on or what is chosen, the cover count, the vague tell's line, the public
    record's crack count. docs/ui-contracts.md d1debate (E8)."""
    # ---- UI_V2_DMG_PREVIEW (ref preview.py): 議論 with the chosen claim in a normal round, from the round-start state
    # and only what the player sees: her combo (+1 for this link), 破竹, his 破防, 承接 (same issue as the link it
    # follows or a scripted pair, d1uiCont), restated (d1State kc_<claim>); a red-crack claim first withdraws the claims
    # it contradicts (d1uiExcl), so it follows the link left last
    g.tget("pvCatch", "d1uiClaim", "catch", "scRow", "number")
    g.tget("pvIss", "d1uiClaim", "issue", "scRow")
    g.mget("pvKnock", "d1State", g.fmt("pvKnK", "kc_{a}", "s_claim"))
    g.n("pvCrkN", g.b("pvCrkB", "scCrack"))
    for i in (1, 2, 3):
        g.cget(f"pvE{i}", "d1PChain", g.x(f"pvI{i}", f"pcN - {i}"))
        cols = "abcdefgh"[:xn()]
        for j, c in enumerate(cols, start=1):
            g.n(f"pvX{i}{c}", g.cmp(f"pvX{i}{c}C", f"pvE{i}", f"exX{j}"))
        g.x(f"pvOut{i}", f"pvCrkN && exRow >= 0 && (" + " || ".join(f"pvX{i}{c}" for c in cols) + ")")
    g.x("pvPos", "!pvOut1 ? 1 : !pvOut2 ? 2 : 3")
    g.x("pvHas", "pcN - pvPos >= 0")
    prev = ssel(g, "pvPrev", [(T("pvP1", "pvPos == 1"), "pvE1"), (T("pvP2", "pvPos == 2"), "pvE2")], "pvE3")
    g.tget("pvPrevIss", "d1uiClaim", "issue", g.tfind("pvPrevRow", "d1uiClaim", "id", prev))
    g.n("pvSameIss", g.cmp("pvSameC", "pvPrevIss", "pvIss"))
    g.tfind("pvContRow", "d1uiCont", "id", g.fmt("pvContId", "{a}:{b}", prev, "s_claim"))
    g.n("pvSophN", g.b("pvSophB", "scSoph"))
    g.n("pvBrkN", g.b("pvBrkB", "L_Broken"))
    g.x("pvVal", f"(pvCatch ? {M.BASE_CATCH} : pvSophN ? {M.BASE_SOPH} : {M.BASE_PROPER})"
                 f" * (1 + {M.COMBO_STEP} * (min(L_PCombo + 1, {M.COMBO_CAP}) - 1))"
                 f" * ((pvHas && (pvSameIss || pvContRow >= 0)) ? {M.CONTINUATION} : 1)"
                 f" * ((!pvCatch && pvKnock > 0) ? {M.RERAISE_MULT} : 1)"
                 f" * (1 + {M.HACHIKU_STEP} * L_Hachiku) * (pvBrkN ? {M.BROKEN_BONUS} : 1)")
    # staged: not for a claim that will be noted or refused (d1sClaimSource not table; the warning says so)
    g.x("pvShow", "act == 1 && hasClaimN && modeN == 0 && d_ph == 1" + (" && (lkSrcTabN || lkSrcNoneN)" if STAGED
                                                                      else ""))
    # staged: a whole number (WN), as the system lines and the floats
    pv = g.textf("pvT", key="UI_V2_DMG_PREVIEW", n=g.x("pvR", WN("pvVal") if STAGED else R2("pvVal")))
    g.edge(g.sel("pvwOut", "pvShow_t", pv, g.k("")), f"{P}.preview_text")
    # ---- UI_V2_CLAIM_CRACK_COST: the chosen claim contradicts her record ({n} = the rule's red-crack cost)
    g.x("ccOn", "needClaim && hasClaimN && pvCrkN && d_ph == 1")
    cc = g.textf("ccT", key="UI_V2_CLAIM_CRACK_COST", n=g.k(M.CONTRADICTION))
    g.edge(g.sel("ccOut", "ccOn_t", cc, g.k("")), f"{P}.crack_cost_text")
    # ---- the one-line description (_DESC): what the pointer is on (out port `hover`: act2 / act3 / act4 / guard or a
    # claim id), else the chosen claim (sophistry, 抓住他的話), else the chosen action, else cover when armed. A sound
    # claim has no description; 打迷糊仗 after a 打迷糊仗 last round (d1State sstk, the stall streak) warns instead.
    g.put("hv", f"{P}.hover")
    g.mget("dsStreak", "d1State", g.k("sstk"))
    hrow = g.tfind("hvRow", "d1uiClaim", "id", "hv")
    g.tget("hvCatch", "d1uiClaim", "catch", hrow, "number")
    g.mget("hvSoph", "d1ClaimSoph", "hv")
    g.n("hvA2", g.cmp("hvA2C", "hv", g.k("act2")))
    g.n("hvA3", g.cmp("hvA3C", "hv", g.k("act3")))
    g.n("hvA4", g.cmp("hvA4C", "hv", g.k("act4")))
    g.n("hvGd", g.cmp("hvGdC", "hv", g.k("guard")))
    g.x("hvClaim", "hvRow >= 0 ? (hvCatch ? 6 : hvSoph ? 5 : 0) : 0")
    g.x("hvAct", "modeN == 0 ? (hvA2 ? 2 : hvA3 ? 3 : hvA4 ? 4 : hvGd ? 7 : 0) : 0")
    g.x("selClaimD", "needClaim && hasClaimN ? (pvCatch ? 6 : pvSophN ? 5 : 0) : 0")
    g.x("selActD", "modeN == 0 ? (act == 2 ? 2 : act == 3 ? 3 : act == 4 ? 4 : d_armed ? 7 : 0) : 0")
    g.x("dsI0", "hvAct > 0 ? hvAct : hvClaim > 0 ? hvClaim : selClaimD > 0 ? selClaimD : selActD")
    g.x("dsI", "d_ph != 1 ? 0 : (dsI0 == 4 && dsStreak > 0) ? 8 : dsI0")
    desc = g.lookup("dsKey", ["", "", "UI_V2_REBUT_CUT_DESC", "UI_V2_REBUT_TOPPLE_DESC", "UI_V2_ACT_STALL_DESC",
                              "UI_V2_CLAIM_SOPH_DESC", "UI_V2_SEIZE_DESC", "UI_V2_SUPPORT_DESC",
                              "UI_V2_ACT_STALL_REPEAT"], "dsI")
    g.edge(g.text("dsT", desc), f"{P}.desc_text")
    # ---- UI_V2_SUPPORT_LEFT on the cover button (cover is once per debate: 1 left until used)
    g.edge(g.textf("glT", key="UI_V2_SUPPORT_LEFT", n=g.x("glN", "L_GuardUsed ? 0 : 1")), f"{P}.guard_left_text")
    # ---- UI_V2_TELL_POSSIBLE: a vague tell's two candidate actions, the starred one followed by UI_V2_TELL_LIKELY
    names = ["UI_V2_OPP_ASSERT", "UI_V2_OPP_PRESS", "UI_V2_OPP_REBUT", "UI_V2_OPP_DODGE", "UI_V2_LAST_CARD"]
    g.text("tlLk", g.k("UI_V2_TELL_LIKELY"))
    parts = []
    for nm, code, star in (("tpA", "ta", "starA"), ("tpB", "tb", "starB")):
        g.text(nm + "N", g.lookup(nm + "K", names, g.x(nm + "I", f"clamp({code}, 0, 4)")))
        parts.append(g.sel(nm, g.b(nm + "Sb", star), g.fmt(nm + "S", "{a} \u2605{b}", nm + "N", "tlLk"), nm + "N"))
    tp = g.textf("tpT", key="UI_V2_TELL_POSSIBLE", a=parts[0], b=parts[1])
    g.x("tpOn", "!tellClearN && ta >= 0 && tb >= 0 && tellOn")
    g.edge(g.sel("tpOut", "tpOn_t", tp, g.k("")), f"{P}.tell_possible")
    # ---- UI_V2_RECORD_CRACKS: the public record's heading (the cracks on her record when the round was shown)
    g.edge(g.textf("rcCrT", key="UI_V2_RECORD_CRACKS", n="L_Cracks"), f"{P}.record_cracks")


# ================================================================================================ staged (§4.16)
# The drama (docs/debate-drama-v2.md; oracle ref lines.py staged_* / drama.py): the scene selection is compiled from
# the scene tables (data/d1sScene*.json, built by tools/build_data.py from drama.flow_tables) into one expression per
# index row and per condition, over the drama state (map usD, the doc's §2 keys) and the event's context (the record
# being played). CLAIM_SCENES False leaves out the claim-level rows (drama.claim_level: kind prefix, or only the
# events claim_land / claim_cut / claim_dismantle), as staged_debate_steps(claim_scenes=False) does. On: the claim
# event is looked ahead at the round record (staged_lookahead) and its prefix and scene play there, before the cut
# opener (the scene replaces her line and the exchange's default lines: d1suiRepl), the recall plays the claim's land
# version from its row 2, and a do:break scene silences his re-raise line (docs/debate-drama-v2.md §5.1).
CLAIM_SCENES = True
EV_CODE = {"entryStart": 1, "entryReason": 2, "entryCorrect": 3, "entryWrong": 4, "entryEnd": 5, "stageOpen": 6,
           "stageEnd": 7, "claimNoted": 11, "claimBlocked": 12, "roundLimit": 13}
PRE_SCENE = ("entryStart", "entryReason", "entryCorrect", "entryWrong", "entryEnd", "claimNoted", "claimBlocked",
             "stageEnd")        # their scene plays before the record's main step (the host speaks, then the line)
POST_SCENE = ("stageOpen", "roundLimit")     # after it
STAGED_KINDS = ("stageOpen", "claimNoted", "claimBlocked", "rebutVoid", "recall", "recallVoid", "claimLand",
                "claimCut", "claimDismantle", "thesisVoid", "retractCard", "cardDropped", "stageEnd",
                "keystoneBreak", "roundLimit", "entryStart", "entryReason", "entryCorrect", "entryWrong", "entryEnd")
CLAIM_EVENT_CODES = (8, 9, 10)
# The round-start events (ref lines.round_start_event / press_steps): no record starts them; the press run (u1 prs = the
# event's code) after the playback, before the round is shown. stage_last_round (design 0bbc7af, 16.14): the last
# round of a stage that is not the final; rounds_left_4 / rounds_left_1 (design ca69901, the police van): 4 / 1
# rounds left of the debate's limit, that round included (the van wins over stage_last_round)
EV_STAGE_LAST, EV_LEFT4, EV_LEFT1 = 14, 15, 16
EV_LAST = 16
DRAMA_KEYS = ("dStg", "dRsn", "dEnt", "dSw", "dNote", "dRnd", "dHeld", "dScR")
# the playback's own steps (u1.intro): 1 S07 L004, 2 S07 L001 (narration), 3 her pick (entry), 10.. the win outro,
# 20.. the loss outro (ref lines.staged_opening / staged_outro)
INTRO_L004, INTRO_L001, INTRO_PICK, INTRO_WIN, INTRO_LOSS = 1, 2, 3, 10, 20
# the screen's sequence (u1.seq): 1 S07 L001, 2 entry records, 3 the cards offered, 4 her pick shown, 5 L004 and the
# first stage's opening, 6 the debate's rounds, 7 the lines after it, 8 the result overlay
SEQ_L001, SEQ_ENTRY, SEQ_CARDS, SEQ_PICK, SEQ_OPEN, SEQ_DEBATE, SEQ_OUTRO, SEQ_RESULT = range(1, 9)
OPS = {0: None, 1: "==", 2: ">=", 3: "<=", 4: ">", 5: "<"}


def xn() -> int:
    """The d1uiExcl columns: the most exclusive claims a claim has (2 in D01, 3 in the staged data)."""
    return max([2] + [len(c.exclusive) for c in CH.claims.values()])


def excl_pick(g: Graph, T, pfx: str, row: str) -> None:
    """The earliest public-record row among a claim's exclusive claims (d1uiExcl columns x<i>, u1Used): <pfx>Has,
    <pfx>CatchK, <pfx>SellK (ref lines.excl_other / excl_keys)."""
    n = xn()
    for i in range(1, n + 1):
        g.tget(f"{pfx}X{i}", "d1uiExcl", f"x{i}", row)
        g.tget(f"{pfx}C{i}", "d1uiExcl", f"catch{i}", row)
        g.tget(f"{pfx}S{i}", "d1uiExcl", f"sell{i}", row)
        g.n(f"{pfx}H{i}", g.mhas(f"{pfx}Hm{i}", "u1Used", f"{pfx}X{i}"))
        g.mget(f"{pfx}I{i}", "u1Used", f"{pfx}X{i}")
    g.x(f"{pfx}Has", f"{row} >= 0 && (" + " || ".join(f"{pfx}H{i}" for i in range(1, n + 1)) + ")")
    for i in range(1, n + 1):
        others = " && ".join(f"(!{pfx}H{j} || {pfx}I{i} < {pfx}I{j})" for j in range(1, n + 1) if j != i)
        g.x(f"{pfx}E{i}", f"{pfx}H{i} && {others}")
    for nm, col in (("CatchK", "C"), ("SellK", "S")):
        ssel(g, f"{pfx}{nm}", [(T(f"{pfx}{nm}{i}", f"{pfx}E{i}"), f"{pfx}{col}{i}") for i in range(1, n)],
             f"{pfx}{col}{n}")


def staged_keys_of() -> tuple[tuple, tuple]:
    """The staged screen's own u1 / u1S keys (renamed with the maps)."""
    if not STAGED:
        return (), ()
    return (("seq", "held", "zPre", "zPost", "zGo", "zPh", "zS", "zM", "zE", "zL", "zDisp", "inRec", "nxSE", "tmo",
             "eon", "ew", "epk", "ansAt", "rsHold", "zCS1", "zLR", "prs", "adv", "advR"),
            ("rcl",))


def drama_data() -> dict:
    """The scene tables as the flow reads them (data/, built by tools/build_data.py build_staged)."""
    out = {}
    for t in ("d1sScene", "d1sSceneRow", "d1sSceneCond", "d1sSceneFlag", "d1sSceneEntry", "d1sSceneEntryCard"):
        out[t] = json.loads((ROOT / "data" / f"{t}.json").read_text(encoding="utf-8"))
    return out


def claim_level(row: dict) -> bool:
    """ref drama.claim_level on a d1sScene row (events = bits of the event codes)."""
    codes = {c for c in range(1, EV_LAST + 1) if row["events"] >> c & 1}
    return row["kind"] == 2 or codes <= set(CLAIM_EVENT_CODES)


def cond_exprs(g: Graph, T, dd: dict) -> dict[int, str]:
    """One expression per condition id (DNF: clauses or'ed, terms and'ed; docs/debate-drama-v2.md §2.2), over the
    drama state (dz_<key>) and the context values (zx_*). Returns cond id -> value name (0 = true)."""
    by: dict[int, dict[int, list]] = {}
    for r in dd["d1sSceneCond"]:
        by.setdefault(r["cond"], {}).setdefault(r["clause"], []).append(r)
    out = {0: "1"}

    def term(t) -> str:
        c, op, arg = t["code"], OPS[t["op"]], t["arg"]
        if c == 1:
            e = "dz_dEnt == 1"
        elif c == 2:
            e = f"dz_dRsn {op} {arg}"
        elif c == 3:
            e = "zx_won"
        elif c == 4:
            e = "zx_broken"
        elif c == 5:
            e = "dz_dNote != 0 && zx_noteStg == dz_dStg"
        elif c == 6:
            e = "dz_dNote != 0"
        elif c == 7:
            e = "zx_closed"
        elif c == 8:
            e = f"dz_dSw {op} {arg}"
        elif c == 9:
            e = f"zx_oppHp * 100 {op} {arg} * zx_oppMax"
        elif c == 10:
            e = "zx_off"
        elif c == 11:
            e = f"zx_pp {op} zx_op"
        elif c == 12:
            e = f"dz_dF{arg} > 0"
        elif c == 13:
            fl = range(len(dd["d1sSceneFlag"])) if arg < 0 else (arg,)
            e = " || ".join(f"(dz_dF{i} == dz_dRnd && dz_dRnd > 0)" for i in fl)
        elif c == 14:
            e = f"dz_dP{arg} == 1"
        else:
            raise SystemExit(f"d1sSceneCond: unknown term code {c}")
        return f"(!({e}))" if t["neg"] else f"({e})"
    for cid, clauses in sorted(by.items()):
        expr = " || ".join("(" + " && ".join(term(t) for t in terms) + ")" for _, terms in sorted(clauses.items()))
        g.x(f"zc{cid}", f"({expr}) ? 1 : 0")
        out[cid] = f"zc{cid}"
    return out


def staged_start(g: Graph, T, setn, sets, stT: str) -> None:
    """The step's first beat (staged): the entry exchange starts (world.d1sEntryStart; its records are read after S07
    L001), and S07 L001 plays as the playback's own step (ref lines.staged_opening)."""
    g.edge(stT, "world.d1sEntryStart")
    for k, v in (("intro", INTRO_L001), ("seq", SEQ_L001), ("eon", 1), ("ph", 2), ("pb", 2), ("sub", 0), ("ev", 999),
                 ("sr", -1), ("zS", -1), ("zM", -1)):
        setn(stT, k, g.k(v))


def staged_player(g: Graph, T, setn, sets, stage, dd: dict):
    """The drama's scene player (docs/debate-drama-v2.md §4): a record's scene run (u1 zGo) picks the prefix and the
    main scene for the record's event (zk<n>: the index row's candidacy; the chain-head rule; the claim events' one
    scene a round; the press run's stage_last_round), then plays their rows one a click (a row whose line condition
    fails is skipped), follows `next` (scene: when its stage, once and condition hold
    now; do:land_noted_claim: the recalled claim's line, there being no land version without the claim scenes), marks
    dP<n>, sets the excuse flags (dF<i>) of the lines and scenes it plays, and gives the playback back (pb 2 before
    the record's main step, 6 after it). Returns sw (the row's columns), scShow, scLineP, scCardLine."""
    import d1s_strings as DS
    from sherefox_ref.v2 import drama as D
    from sherefox_ref.v2 import known as K
    dr = D.load()
    if list(dr.claims) != [c for c in CH.claims]:
        raise SystemExit("drama claims and the staged chapter's claims differ in order (dNote = claim index + 1)")
    scenes = dd["d1sScene"]
    flags = dd["d1sSceneFlag"]
    for k in DRAMA_KEYS:
        g.mget("dz_" + k, "usD", g.k(k))
    for r in scenes:
        g.mget(f"dz_dP{r['no']}", "usD", g.k(f"dP{r['no']}"))
    for i in range(len(flags)):
        g.mget(f"dz_dF{i}", "usD", g.k(f"dF{i}"))
    # the event's context (Ctx): the record's fields; his credibility and guard at the round's start (latched); the
    # percentages after the round (the engine's outputs)
    g.x("zx_won", "k_stageEnd && n4 == 1")
    g.x("zx_broken", "k_stageEnd && n5 == 1")
    g.x("zx_closed", "k_claimBlocked && n3 < n2")
    g.lookup("zx_noteStg", [-9] + [K.claim_stage(CH, c) for c in dr.claims], "dz_dNote")
    g.put("zx_oppHp", g.p("L_OppHp"))
    g.put("zx_oppMax", g.p("L_OppMax"))
    g.put("zx_off", g.p("L_Broken"))
    g.put("zw_php", "world.d1PlayerHp")
    g.put("zw_ohp", "world.d1OppHp")
    g.x("zx_pp", "zw_php / L_PlayerMax")
    g.x("zx_op", "zw_ohp / L_OppMax")
    # the round record: the looked-ahead claim event (staged_lookahead); a recall's land version: the recalled claim
    g.x("zEv", "d_prs > 0 ? d_prs : k_round ? zLaEv : "
               + " : ".join(f"k_{k} ? {c}" for k, c in EV_CODE.items()) + " : 0")
    zClaim = g.sel("zClaim", T("zClaimOn", "k_claimNoted || k_claimBlocked"), g.fmt("zClF1", "{a}", "f1"),
                   g.sel("zClaimR", "kc_round", "zLaClaim",
                         g.sel("zClaimL", T("zClaimLOn", "d_zLR == 1"), "s_rcl", g.k(""))))
    zCard = g.sel("zCard", "kc_round", "zLaCard", g.k(""))
    conds = cond_exprs(g, T, dd)
    targets: dict[int, list[int]] = {}
    for r in scenes:
        if r["next"] == 1 and not (not CLAIM_SCENES and claim_level(r)):
            targets.setdefault(r["next_scene"], []).append(r["no"])
    for r in scenes:
        no = r["no"]
        if not CLAIM_SCENES and claim_level(r):
            g.x(f"zk{no}", "0")
            g.x(f"zo{no}", "0")
            continue
        codes = [c for c in range(1, EV_LAST + 1) if r["events"] >> c & 1]
        parts = ["(" + " || ".join(f"zEv == {c}" for c in codes) + ")"]
        stg = "1" if r["stage"] == -1 else f"dz_dStg == {r['stage']}"
        once = f"dz_dP{no} == 0" if r["once"] else "1"
        parts += [stg, once]
        if r["claims"]:
            names = []
            for j, c in enumerate(r["claims"].split("|")):
                g.n(f"zcl{no}_{j}", g.cmp(f"zcl{no}_{j}C", zClaim, g.k(c)))
                names.append(f"zcl{no}_{j}")
            parts.append("(" + " || ".join(names) + ")")
        if r["card"]:
            g.n(f"zcd{no}", g.cmp(f"zcd{no}C", zCard, g.k(r["card"])))
            parts.append(f"zcd{no}")
        cnd = conds[r["cond"]] if r["cond"] else "1"
        parts.append(f"{cnd} == 1" if r["cond"] else "1")
        g.x(f"zk{no}", " && ".join(parts) + " ? 1 : 0")
        # chained: stage, once and condition now (the event and its claims are not asked again)
        g.x(f"zo{no}", f"{stg} && {once} && " + (f"{cnd} == 1" if r["cond"] else "1") + " ? 1 : 0")
    # do:land_noted_claim (drama.land_scene): the first scene row started by claim_land for the recalled claim whose
    # stage, once and condition hold now (no card; not the round's land / cut scene)
    land = "-1"
    for r in reversed(scenes):
        no = r["no"]
        if not CLAIM_SCENES or r["kind"] != 1 or not (r["events"] >> 8 & 1) or r["card"]:
            continue
        stg = "1" if r["stage"] == -1 else f"dz_dStg == {r['stage']}"
        once = f"dz_dP{no} == 0" if r["once"] else "1"
        names = []
        for j, c in enumerate(r["claims"].split("|") if r["claims"] else ()):
            g.n(f"zcll{no}_{j}", g.cmp(f"zcll{no}_{j}C", "s_rcl", g.k(c)))
            names.append(f"zcll{no}_{j}")
        cnd = f"{conds[r['cond']]} == 1" if r["cond"] else "1"
        g.x(f"zkL{no}", " && ".join([stg, once, "(" + " || ".join(names) + ")" if names else "1", cnd]) + " ? 1 : 0")
        land = f"zkL{no} ? {no} : ({land})"
    g.x("zLand", land)
    g.tfind("zLandRow", "d1sSceneRow", "scene", g.tostr("zLandText", "zLand"))
    for r in scenes:
        no = r["no"]
        excl = " || ".join(f"zk{q}" for q in targets.get(no, ()))
        g.x(f"zq{no}", f"zk{no} && !({excl})" if excl else f"zk{no}")
    pf = "-1"
    mn = "-1"
    for r in reversed(scenes):
        if r["kind"] == 2:
            pf = f"zq{r['no']} ? {r['no']} : ({pf})"
        else:
            mn = f"zq{r['no']} ? {r['no']} : ({mn})"
    g.x("zPfx", pf)
    claim_ev = " || ".join(f"zEv == {c}" for c in CLAIM_EVENT_CODES)
    g.x("zMain", f"(({claim_ev}) && dz_dScR == dz_dRnd && dz_dRnd > 0) ? -1 : ({mn})")
    g.x("zFirst", "zPfx >= 0 ? zPfx : zMain")

    def mark(pulse: str, name: str, no: str) -> None:
        g.edge(pulse, g.eff(name, "atrium.map.set", "usD", key=g.fmt(name + "K", "dP{a}", no), value=g.k(1)))
    # ---- a run starts
    goP = stage("zGoG", "d_zGo == 1", "zGo")
    noRun = g.when("zNoRunG", goP, T("zNoRun", "zFirst < 0"))
    runP = g.when("zRunG", goP, T("zRunOk", "zFirst >= 0"))
    for k, v in (("sc", 1), ("sFrom", 0), ("sNx", 1), ("zL", 0), ("sShow", 0), ("sAt", 0)):
        setn(runP, k, g.k(v))
    setn(runP, "zS", "zFirst")
    setn(runP, "zM", g.x("zMNew", "zPfx >= 0 ? zMain : -1"))
    setn(runP, "zE", "zEv")
    setn(runP, "zLR", g.k(0))
    mark(runP, "zMk0", "zFirst")
    # the round's claim scene (not a prefix alone): it replaces the exchange's default lines (u1 zCS1, d1suiRepl) and
    # it is the round's one land / cut scene (dScR, drama._mark)
    clmRun = g.when("zClmRunG", runP, T("zClmRun", "k_round && zMain >= 0 && d_prs == 0"))
    setn(clmRun, "zCS1", g.x("zCS1New", "zMain + 1"))
    g.edge(clmRun, g.eff("zScRSet", "atrium.map.set", "usD", key=g.k("dScR"), value="dz_dRnd"))
    # a round_limit scene replaces UI_V2_TIME_UP (drama.EVENT_REPLACED, d1sSceneReplace)
    setn(g.when("zTmoG", runP, T("zTmoOn", "zEv == 13 && zMain >= 0")), "tmo", g.k(1))
    # ---- the next row of the scene (one a beat until one plays)
    step = stage("scStepG", "d_sc == 1 && d_sNx == 1")
    g.tostr("zSText", "d_zS")
    g.tfind("zRowF", "d1sSceneRow", "scene", "zSText", frm=g.p("d_sFrom"))
    g.tget("zRc", "d1sSceneRow", "cond", "zRowF", "number")
    row_conds = sorted({r["cond"] for r in dd["d1sSceneRow"]} - {0})
    rc = "1"
    for c in reversed(row_conds):
        rc = f"zRc == {c} ? {conds[c]} : ({rc})"
    g.x("zRowOk", rc)
    lineEnd = g.when("zLineEndG", step, T("zLineEnd", "d_zL == 1"))
    showRow = g.when("zShowRowG", step, T("zShowRow", "d_zL == 0 && zRowF >= 0 && zRowOk"))
    setn(showRow, "sr", "zRowF")
    setn(showRow, "sFrom", g.x("zFromN", "zRowF + 1"))
    for k, v in (("sNx", 0), ("sShow", 1), ("zDisp", 1)):
        setn(showRow, k, g.k(v))
    setn(g.when("zSkipRowG", step, T("zSkipRow", "d_zL == 0 && zRowF >= 0 && !zRowOk")), "sFrom", "zFromN")
    sEnd = g.when("zSceneEndG", step, T("zSceneEnd", "d_zL == 0 && zRowF < 0"))
    # the excuse flags a finished scene sets (§2.3: not in a noted / refused round, not in the opening)
    for i, f in enumerate(flags):
        nos = [int(x) for x in f["sceneNos"].split("|") if x]
        if not nos:
            continue
        cond = "(" + " || ".join(f"d_zS == {x}" for x in nos) + f") && dz_dRnd > 0 && !dz_dHeld && dz_dF{i} == 0"
        g.edge(g.when(f"zFlS{i}G", sEnd, T(f"zFlS{i}", cond)),
               g.eff(f"zFlS{i}E", "atrium.map.set", "usD", key=g.k(f"dF{i}"), value="dz_dRnd"))
    g.tget("zNxK", "d1sScene", "next", "d_zS", "number")
    g.tget("zNxS", "d1sScene", "next_scene", "d_zS", "number")
    g.tget("zNxDo", "d1sScene", "next_do", "d_zS", "number")
    co = "0"
    for r in reversed(scenes):
        co = f"zNxS == {r['no']} ? zo{r['no']} : ({co})"
    g.x("zCoV", co)
    toMain = g.when("zToMainG", sEnd, T("zToMain", "d_zM >= 0"))
    setn(toMain, "zS", "d_zM")
    setn(toMain, "zM", g.k(-1))
    setn(toMain, "sFrom", g.k(0))
    mark(toMain, "zMk1", "d_zM")
    g.x("zChainOn", "zNxK == 1 && zCoV == 1")
    g.x("zLandOn", "zNxK == 3 && zNxDo == 1 && d_inRec == 1")
    toChain = g.when("zToChainG", sEnd, T("zToChain", "d_zM < 0 && zChainOn"))
    setn(toChain, "zS", "zNxS")
    setn(toChain, "sFrom", g.k(0))
    mark(toChain, "zMk2", "zNxS")
    # do:land_noted_claim (drama.land_noted): the recalled claim's land version from its row 2 (row 1 is her line,
    # said when it was noted); it is marked played but is not the round's scene and replaces nothing
    toLand = g.when("zToLandG", sEnd, T("zToLand", "d_zM < 0 && !zChainOn && zLandOn && zLand >= 0"))
    setn(toLand, "zS", "zLand")
    setn(toLand, "sFrom", g.x("zLandFrom", "zLandRow + 1"))
    setn(toLand, "zLR", g.k(1))
    mark(toLand, "zMk3", "zLand")
    # without a land version: her line of the recalled claim
    toLine = g.when("zToLineG", sEnd, T("zToLine", "d_zM < 0 && !zChainOn && zLandOn && zLand < 0"))
    for k, v in (("zL", 1), ("sShow", 1), ("sNx", 0), ("zDisp", 1), ("sr", -1)):
        setn(toLine, k, g.k(v))
    runEnd = g.when("zRunEndG", sEnd, T("zRunEnd", "d_zM < 0 && !zChainOn && !zLandOn"))
    done = g.merge("zDone", noRun, lineEnd, runEnd)
    for k, v in (("sc", 0), ("sNx", 0), ("zL", 0), ("zLR", 0)):
        setn(done, k, g.k(v))
    setn(done, "pb", g.x("zBack", "d_zPh == 1 ? 2 : d_zPh == 3 ? 0 : 6"))
    # the press run (zPh 3, staged_end): the round is shown after it (HOLD later, as after the playback)
    prsEnd = g.when("zPrsEndG", done, T("zPrsEnd", "d_zPh == 3"))
    setn(prsEnd, "prs", g.k(0))
    setn(prsEnd, "rsAt", "endSoon")
    # ---- the row shown: its columns (the recalled claim's line: Sherefox on the playback's stage)
    sr = g.p("d_sr")
    sw = {}
    for col in ("who", "text", "key", "slot_l", "slot_c", "slot_r", "swap_claim"):
        sw[col] = g.tget("sw_" + col, "d1sSceneRow", col, sr)
    for col, src in (("face", "faceCode"), ("focus", "focus"), ("style", "style"), ("spot", "spot"),
                     ("grade", "grade"), ("zoom", "zoom"), ("flash", "flash"), ("shake", "shake"), ("speed", "speed"),
                     ("fill", "claim_fill")):
        sw[col] = g.tget("sw_" + col, "d1sSceneRow", src, sr, "number")
    g.n("zLN", g.cmp("zLC", g.p("d_zL"), g.k(1)))
    g.tget("zRclLine", "d1uiClaim", "line", g.tfind("zRclRow", "d1uiClaim", "id", "s_rcl"))
    # a swap for the event's claim (claim-level rows only in D01: d1suiSwap, `<row>:<claim>`)
    g.tget("zSwapK", "d1suiSwap", "text", g.tfind("zSwapRow", "d1suiSwap", "id", g.fmt("zSwapId", "{a}:{b}", sr, zClaim)))
    g.x("zSwapOn", "zSwapRow >= 0")
    txt = g.sel("zTxtSw", "zSwapOn_t", "zSwapK", sw["text"])
    sw["text"] = g.sel("zTxt", "zLC", "zRclLine", txt)
    sw["who"] = g.sel("zWho", "zLC", g.k("SPK_SHEREFOX"), sw["who"])
    for col, dv in (("slot_l", g.k("sherefox")), ("slot_c", "s_cen"), ("slot_r", g.k("cedric"))):
        sw[col] = g.sel("zSl_" + col, "zLC", dv, sw[col])
    sw["focus"] = g.x("zFocus", "zLN ? 1 : sw_focus")
    sw["style"] = g.x("zStyle", "zLN ? 0 : sw_style")
    # {claim}: the event's claim, else the noted one (drama.rows_of / _chain), its short label
    g.tget("zFillEv", "d1uiClaim", "short", g.tfind("zFillRow", "d1uiClaim", "id", zClaim))
    g.lookup("zFillNote", [""] + [DS.staged_key(f"CLM_D01_{c}_SHORT") for c in dr.claims], "dz_dNote")
    g.n("zClaimHasN", g.cmp("zClaimHas", zClaim, g.k(""), "ne"))
    sw["fillKey"] = g.sel("zFillK", "zClaimHas", "zFillEv", "zFillNote")
    show = stage("scShowG", "d_sShow == 1", "sShow")
    # every row is a line (no title cards since 16.14: drama.build rejects fx card)
    lineP = g.when("scLineG", show, T("scLineOk", "d_sc == 1"))
    setn(g.when("scSkipG", f"{P}.skip", T("scSkipOk", "d_sc == 1 && d_sAt == 0 && d_sNx == 0 && d_sShow == 0")),
         "sNx", g.k(1))
    # the excuse flags of the lines a row says (its own string id: the row's key, the recalled claim's line)
    rkey = g.sel("zFlKey", "zLC", "zRclLine", sw["key"])
    for i, f in enumerate(flags):
        ids = [x for x in f["lines"].split("|") if x]
        if not ids:
            continue
        for j, k in enumerate(ids):
            g.n(f"zFlR{i}_{j}", g.cmp(f"zFlR{i}_{j}C", rkey, g.k(k)))
        cond = "(" + " || ".join(f"zFlR{i}_{j}" for j in range(len(ids))) + \
            f") && dz_dRnd > 0 && !dz_dHeld && dz_dF{i} == 0"
        g.edge(g.when(f"zFlR{i}G", lineP, T(f"zFlR{i}", cond)),
               g.eff(f"zFlR{i}E", "atrium.map.set", "usD", key=g.k(f"dF{i}"), value="dz_dRnd"))
    return sw, show, lineP, None


def staged_aux_swaps() -> list[dict]:
    """d1suiSwap: a scene row's text for a claim (drama scene_line_swaps): id `<row index>:<claim>`, staged key."""
    import d1s_strings as DS
    rows = json.loads((ROOT / "data" / "d1sSceneRow.json").read_text(encoding="utf-8"))
    out = []
    for i, r in enumerate(rows):
        if r["swap_claim"]:
            for c, t in zip(r["swap_claim"].split("|"), r["swap_key"].split("|")):
                out.append({"id": f"{i}:{c}", "text": DS.staged_key(t)})
    return out


def staged_aux_repl() -> list[dict]:
    """d1suiRepl: the default lines a claim scene replaces (ref lines._Staged.claim_scene: the keys of its rows as
    they play for the event's claim, after swaps; drama.EXTRA_REPLACED): id `<index row>:<claim>:<key>`, the key as
    the playback names it (raw, and its staged key D1S_<id> where that differs). Claim-level scene rows have no line
    conditions (checked)."""
    import d1s_strings as DS
    from sherefox_ref.v2 import drama as D
    dr = D.load()
    out, seen = [], set()
    for r in dr.index:
        if r.kind != "scene" or not set(r.events) & set(D.CLAIM_EVENTS):
            continue
        for c in r.claims:
            keys = []
            for x in dr.rows[r.scene]:
                if not x.cond.empty:
                    raise SystemExit(f"{r.scene}:{x.line}: a claim scene's row with a line condition (d1suiRepl)")
                k = dict(x.swaps).get(c, x.existing_id)
                if k:
                    keys.append(k)
            keys += list(D.EXTRA_REPLACED.get(r.scene, ()))
            for k in keys:
                for kk in (k, DS.staged_key(k)):
                    rid = f"{r.no}:{c}:{kk}"
                    if rid not in seen:
                        seen.add(rid)
                        out.append({"id": rid, "scene": r.scene})
    return out


def staged_repl_keys() -> set:
    """Every key some claim scene replaces (d1suiRepl)."""
    return {r["id"].split(":", 2)[2] for r in staged_aux_repl()}


def staged_lookahead(g: Graph, lockT: str) -> None:
    """docs/debate-drama-v2.md §5.1: the round's claim event (the first claimLand / claimCut / claimDismantle record,
    at most one) is looked ahead at the round record: when the playback starts, the round's records are split at |
    into usZ (cleared at the lock); zLaEv = its event code (8 / 9 / 10, 0 none), zLaClaim, zLaCard (cut / dismantle)."""
    g.node("zLaEach", "atrium.coll.forEach", name="d1Events")
    g.edge(lockT, "zLaEach.trigger")
    g.edge("zLaEach.each", add_all(g, "zLaAdd", "usZ", "zLaEach.item", "|"))
    for nm, kind in (("zLiL", "claimLand"), ("zLiC", "claimCut"), ("zLiD", "claimDismantle")):
        g.index_of(nm, "usZ", g.k(kind))
    g.x("zLaEv", "(zLiL >= 0 && (zLiC < 0 || zLiL < zLiC) && (zLiD < 0 || zLiL < zLiD)) ? 8 : "
                 "(zLiC >= 0 && (zLiD < 0 || zLiC < zLiD)) ? 9 : zLiD >= 0 ? 10 : 0")
    g.x("zLaI", "zLaEv == 8 ? zLiL : zLaEv == 9 ? zLiC : zLaEv == 10 ? zLiD : 0")
    g.cget("zLaClaim0", "usZ", g.x("zLaI1", "zLaI + 1"))
    g.cget("zLaCard0", "usZ", g.x("zLaI2", "zLaI + 2"))
    g.x("zLaHas", "zLaEv > 0")
    g.x("zLaHasC", "zLaEv >= 9")
    g.sel("zLaClaim", "zLaHas_t", "zLaClaim0", g.k(""))
    g.sel("zLaCard", "zLaHasC_t", "zLaCard0", g.k(""))


STAGED_NUM = ["d1sStage", "d1sStageCount", "d1sStageFinal", "d1sStageRound", "d1sStageLimit", "d1sStagesWon",
              "d1sLinks", "d1sLinksFinal", "d1sBreakNeed", "d1sNotedStage"]
STAGED_TXT = ["d1sStageIssue", "d1sThesis", "d1sThesisStatus", "d1sStageResult1", "d1sStageResult2", "d1sBreakRow",
              "d1sNoted"]


def staged_latch(g: Graph, rs: str, frR: str) -> None:
    """The staged engine's own outputs (debate-engine-v2 §10.3), latched when a round is shown and when a stage opens
    in the playback (the header shows the new stage from its title card on: staged_parse rcOpenG) (Ls_<x>; before
    round 1 is shown: empty)."""
    trig = g.merge("lsTrig", rs, "rcOpenG.pass")
    # empty until the first stage opens in the playback (its stageOpen record, before its title card), not until
    # round 1 is shown: the stage header shows while method_open plays (the engine's values are there since d1sStart)
    frS = fresh_state(g, "frS", trig)
    g.n("frSN", frS)
    for sig in STAGED_NUM + STAGED_TXT:
        nm = sig[3:]
        g.latch("Lsr_" + nm, f"world.{sig}", trig)
        g.sel("Ls_" + nm, frS, g.k("" if sig in STAGED_TXT else 0), "Lsr_" + nm)


def extras_list() -> list:
    """EXTRAS, and in the staged debate (ref lines.round_steps staged): a noted / refused round says only the claim
    (none of its beats), the staged CHAIN_READY, a recalled claim's red crack, the final stage's break requirement
    after its opening (no recall) or after the recall, the recalled claim's sophistry / psych card / private matter."""
    if not STAGED:
        return EXTRAS
    held = {"xRc", "x09", "x6B", "x6C", "x3C", "xP1"}
    repl = staged_repl_keys()
    out = []
    for nm, where, cond, who, key in EXTRAS:
        if nm in held:
            cond = f"({cond}) && !d_held"
        if nm == "xCo":         # the cut opener is not played when the round's claim scene plays (its count stays)
            cond = f"({cond}) && d_zCS1 == 0"
        if who is not None and key in repl:     # a line the round's claim scene replaces (d1suiRepl)
            cond = f"({cond}) && rpR_{nm} < 0"
        if nm in ("xExC", "xExS"):
            cond = f"({cond}) && !d_inRec"
        if nm == "xCRd":
            key = "SYS_D01_SEG_CHAIN_READY"
        out.append((nm, where, cond, who, key))
        if nm == "xExS":
            out += [("xRcR", "pre", "k_pDmg && c_contradiction && d_inRec", AR, "BEAT_D01_REDCRACK_1"),
                    ("xRxC", "pre", "k_pDmg && c_contradiction && d_inRec && rxHas", CE, "@rxCatchK"),
                    ("xRxS", "pre", "k_pDmg && c_contradiction && d_inRec && rxHas", SH, "@rxSellK")]
    # 16.14: the final stage's break requirement is no step (Arthur's advice when asked: staged_ports)
    out += [("xRcK", "post", "k_recall && n3 == 1 && !rcPsych", None, "SYS_D01_CRACK"),
            ("xRcP", "post", "k_recall && rcPsych && !d_psn", None, "SYS_D01_PSYCH_NOTE"),
            ("xRcV", "post", "k_recall && rcPriv && !rcPvDone", None, "SYS_D01_PRIVATE")]
    return out


def staged_extras_values(g: Graph, T) -> None:
    """The values the staged extra steps and lines read (the record's claim f1: noted / refused / recalled); the
    round's claim scene (u1 zCS1): whether it ends in do:break, and the lookups of the default lines it replaces."""
    g.x("zCSr", "d_zCS1 - 1")
    g.tostr("zCSs", "zCSr")
    g.tget("zCsNx", "d1sScene", "next", "zCSr", "number")
    g.tget("zCsDo", "d1sScene", "next_do", "zCSr", "number")
    g.x("zBrkOn", "d_zCS1 > 0 && zCsNx == 3 && zCsDo == 2")
    repl = staged_repl_keys()
    for nm, _, _, who, key in EXTRAS:
        if who is not None and key in repl:
            g.tfind(f"rpR_{nm}", "d1suiRepl", "id", g.fmt(f"rpI_{nm}", "{a}:{b}:" + key, "zCSs", "zLaClaim"))
    rrow = g.tfind("rcRow", "d1uiClaim", "id", "f1")
    g.tget("rcPsych0", "d1uiClaim", "psych", rrow, "number")
    g.x("rcPsych", "rcPsych0 == 1")
    g.tget("rcPriv0", "d1uiClaim", "private", rrow, "number")
    g.x("rcPriv", "rcPriv0 == 1")
    g.n("rcPvDone", g.mhas("rcPvH", "u1Pv", "f1"))
    g.tget("rcPerson0", "d1uiClaim", "person", rrow)
    g.sel("rcPerson", g.b("rcPersB", "k_recall"), "rcPerson0", "scPerson")
    g.tget("rcLabel", "d1uiClaim", "label", rrow)
    g.sel("segClaimL", T("segClaimOn", "k_claimNoted || k_claimBlocked || k_recall"), "rcLabel", "scLabel")
    g.put("wFinalV", "world.d1sStageFinal")
    g.x("wFinal", "wFinalV == 1")
    # the recalled claim's contradiction pair: the earliest record entry it contradicts (ref lines.excl_other on s2)
    g.tfind("rxRow", "d1uiExcl", "id", "s_rcl")
    excl_pick(g, T, "rx", "rxRow")
    # the keystone lines (§5.4): the stage the round was in (latched)
    g.x("inFinal", "Ls_StageFinal == 1")
    g.sel("segKeyK", "inFinal_t", g.k("SYS_D01_SEG_KEY_FINAL"), g.k("SYS_D01_SEG_KEY_STAGE"))
    g.n("brokeN", g.contains("brokeC", "d1Events", g.fmt("brokeF", "keystoneBreak|{a}|{b}|dismantle", "s_claim", "f2")))
    g.sel("segTopK", g.b("brokeB", "brokeN"), g.k("SYS_D01_SEG_KEY_TOPPLE"), "segKeyK")


def staged_lock(g: Graph, T, setn, lP: str) -> None:
    """§16.3 / §16.4 at the lock: whether the round will be noted / refused (the claim's source for this round,
    d1sClaimSource, as the warning showed it); the drama's round and held flag (docs/debate-drama-v2.md §5)."""
    g.mget("lkSrc", "d1sClaimSource", "s_claim")
    g.n("lkSrcTabN", g.cmp("lkSrcTab", "lkSrc", g.k("table")))
    g.n("lkSrcNoneN", g.cmp("lkSrcNone", "lkSrc", g.k("")))
    g.x("heldNow", "(act == 1 || act == 2 || act == 3) && hasClaimN && !lkSrcTabN && !lkSrcNoneN")
    setn(lP, "held", "heldNow")
    for k, v in (("dRnd", "L_Round"), ("dHeld", "heldNow")):
        g.edge(lP, g.eff("lkD_" + k, "atrium.map.set", "usD", key=g.k(k), value=v))
    for k in ("inRec", "nxSE", "tmo", "zPre", "zPost", "zCS1", "zLR"):
        setn(lP, k, g.k(0))
    g.edge(lP, g.eff("zLaClr", "atrium.coll.clear", "usZ"))


def staged_parse(g: Graph, T, setn, sets, parseRaw: str, waitP: str) -> str:
    """The record's scene run (staged_player) before its main step (PRE_SCENE) or after it (POST_SCENE); the drama
    state the record changes (docs/debate-drama-v2.md §2: the event updates the state, then the scene is chosen).
    Returns the parse pulse of the steps that show."""
    g.x("preRec", " || ".join(f"k_{k}" for k in PRE_SCENE))
    g.x("postRec", " || ".join(f"k_{k}" for k in POST_SCENE))
    # the round's claim scene (prefix, then the scene) plays at the round record after Arthur's warnings and S07 L011
    # and before the cut opener (her line's place; ref lines.round_steps): a scene run at that sub-step
    g.x("clmWant", "k_round && d_sub == xCoP && !d_zPre && zLaEv > 0 && !d_held" if CLAIM_SCENES else "0")
    g.x("preWant", "(isMain && preRec && !d_zPre) || clmWant")
    preGo = g.when("preGoG", parseRaw, "preWant_t")
    parse = g.when("parseOkG", parseRaw, T("parseOk", "!preWant"))
    for k, v in (("zGo", 1), ("zPh", 1), ("zPre", 1), ("pb", 4)):
        setn(preGo, k, g.k(v))
    g.x("postWant", "isMain && postRec && !d_zPost")
    postGo = g.when("postGoG", waitP, "postWant_t")
    for k, v in (("zGo", 1), ("zPh", 2), ("zPost", 1), ("pb", 4)):
        setn(postGo, k, g.k(v))
    applyP = g.merge("dApply", preGo, g.when("dApply2G", parse, T("dApply2", "isMain && !preRec")))

    def dset(name: str, cond: str, key: str, val: str) -> None:
        g.edge(g.when(name + "G", applyP, T(name, cond)), g.eff(name + "E", "atrium.map.set", "usD", key=g.k(key), value=val))
    dset("dRsnS", "k_entryReason || k_entryCorrect || k_entryWrong", "dRsn", "n1")
    dset("dEntS", "k_entryEnd", "dEnt", g.x("dEntV", "n1 == 1 ? 1 : 2"))
    dset("dStgS", "k_stageOpen", "dStg", "n1")
    dset("dSwS", "k_stageEnd", "dSw", "n7")
    g.tfind("dNoteRow", "d1sClaim", "id", "f1")
    dset("dNoteS", "k_claimNoted", "dNote", g.x("dNoteV", "dNoteRow + 1"))
    dset("dNoteC", "k_recall", "dNote", g.k(0))
    setn(g.when("ewG", applyP, T("ewOn", "k_entryWrong")), "ew", "n3")
    # a stage opens: the claim it recalls (the engine's per-stage notes: the one noted earlier that belongs here)
    picks = []
    for i in range(1, CH.acts.n + 1):     # the stages a claim can be noted in (1..N; not the final)
        g.put(f"wSN{i}", f"world.d1sStageNoted{i}")
        g.tget(f"wSN{i}Stg", "d1sClaim", "stage", g.tfind(f"wSN{i}Row", "d1sClaim", "id", f"wSN{i}"), "number")
        picks.append(f"(wSN{i}Row >= 0 && wSN{i}Stg == n1) ? {i}")
    g.x("rcPick", " : ".join(picks) + " : 0")
    opP = g.when("rcOpenG", applyP, T("rcOpen", "k_stageOpen"))
    setn(opP, "inRec", g.x("rcPickOn", "rcPick > 0"))
    rcl = g.k("")
    for i in range(CH.acts.n, 0, -1):
        rcl = g.sel(f"rclSel{i}", T(f"rclIs{i}", f"rcPick == {i}"), f"wSN{i}", rcl)
    sets(opP, "rcl", rcl)
    # the recalled claim enters her public record (u1Rec: its row; u1Used: its first row, ref lines.excl_other)
    rcP = g.when("rcRecG", applyP, T("rcRecOn", "k_recall"))
    g.count("rcRecN", "u1Rec")
    rkey = g.fmt("rcRecKey", "r{a}", "rcRecN")
    g.edge(rcP, g.eff("rcRecAdd", "atrium.coll.add", "u1Rec", value=rkey))
    g.tget("rcShort", "d1uiClaim", "short", "rcRow")
    for coll, val in (("u1RecId", g.fmt("rcF1", "{a}", "f1")), ("u1RecN", "L_Round"), ("u1RecL", "rcShort"),
                      ("u1RecU", g.k("")),
                      ("u1RecS", g.sel("rcRecS", T("rcRecSOn", "n3 == 1"), g.k("UI_V2_CLAIM_SOPH"), g.k(""))),
                      ("u1RecC", g.sel("rcRecC", T("rcRecCOn", "n4 == 1"), g.k("UI_V2_LINK_CRACKED"), g.k("")))):
        g.edge(rcP, g.eff(f"rcRec_{coll}", "atrium.map.set", coll, key=rkey, value=val))
    g.n("rcUsedN", g.mhas("rcUsedH", "u1Used", "rcF1"))
    g.edge(g.when("rcUsedG", rcP, T("rcUsedNew", "!rcUsedN")),
           g.eff("rcUsedSet", "atrium.map.set", "u1Used", key="rcF1", value="rcRecN"))
    # the record after this one is the stage's end: the round's tail goes first, all of it (a tail step has no record:
    # it keeps the flag, so a second tail step also comes before the stage's end; found by tests/check_d1s_fuzz.py)
    g.n("nxSEN", g.cmp("nxSEC", "g0", g.k("stageEnd")))
    g.n("nxSETailN", g.cmp("nxSETailC", "f0", g.k("")))
    setn(parse, "nxSE", g.x("nxSEV", "nxSETailN ? d_nxSE : nxSEN"))
    return parse


def staged_speech(g: Graph, T, MN, SH: str) -> list:
    """The playback's own spoken steps (u1.intro): S07 L001 (narration), her pick in the entry exchange, the lines
    after the debate that have a speaker (ref lines.staged_opening / staged_outro)."""
    g.tget("pickKey", "d1sSceneEntryCard", "key", "pickI")
    out = [(MN("spI2", f"d_intro == {INTRO_L001}"), g.k(""), g.k(LN.ENTRY_PRE[0]))]
    spk = LN.script_speakers()
    for base, keys in ((INTRO_WIN, LN.WIN_LINES), (INTRO_LOSS, LN.LOSS_LINES)):
        for i, k in enumerate(keys):
            if spk.get(k) is not None:
                out.append((MN(f"spO{base + i}", f"d_intro == {base + i}"), g.k(spk[k]), g.k(k)))
    return out


def staged_sys_first(g: Graph, T, MN) -> list:
    """The staged main system lines: the outro's system lines, noted / refused, the recall."""
    spk = LN.script_speakers()
    out = []
    for base, keys in ((INTRO_WIN, LN.WIN_LINES), (INTRO_LOSS, LN.LOSS_LINES)):
        for i, k in enumerate(keys):
            if spk.get(k) is None:
                out.append((MN(f"syO{base + i}", f"d_intro == {base + i}"), k))
    # a wrong pick in the entry: the card's text as the system caption, no speaker (ref lines.staged_opening)
    out.append((MN("syI3", f"d_intro == {INTRO_PICK}"), "@pickKey"))
    out += [(MN("sgNt", "k_claimNoted"), "SYS_D01_SEG_NOTED"), (MN("sgBl", "k_claimBlocked"), "SYS_D01_SEG_BLOCKED"),
            (MN("sgRc", "k_recall"), "SYS_D01_SEG_RECALLED")]      # stageEnd: no line since 16.14 (the host says it)
    return out


def staged_end(g: Graph, T, setn, sets, endT: str, stage) -> None:
    """After the records of a batch (u1.seq): S07 L001 -> the entry's records -> the cards -> her pick -> the answer's
    records ... -> L004 and the first stage's opening -> the rounds -> the lines after the debate -> the result."""
    def clear_fields(pulse: str, sfx: str) -> None:
        for coll in ("u1F", "u1N", "u1G", "u1GN"):
            g.edge(pulse, g.eff(f"eClr{sfx}_{coll}", "atrium.coll.clear", coll))

    def at(name: str, cond: str) -> str:
        return g.when(name, endT, T(name + "On", cond))
    g.put("wEntRes", "world.d1sEntryResult")
    g.n("entDoneN", g.cmp("entDone", "wEntRes", g.k(""), "ne"))
    e1 = at("eL001", f"d_seq == {SEQ_L001}")
    for k, v in (("ev", 0), ("pb", 1), ("seq", SEQ_ENTRY), ("intro", 0)):
        setn(e1, k, g.k(v))
    e2 = at("eCards", f"d_seq == {SEQ_ENTRY} && !entDoneN")
    for k, v in (("seq", SEQ_CARDS), ("pb", 0), ("intro", 0)):
        setn(e2, k, g.k(v))
    e3 = at("eOpen", f"d_seq == {SEQ_ENTRY} && entDoneN")
    for k, v in (("seq", SEQ_OPEN), ("eon", 0), ("intro", INTRO_L004), ("ev", 0), ("pb", 2), ("sub", 0)):
        setn(e3, k, g.k(v))
    clear_fields(e3, "3")
    # the entry's result goes to the engine before d1sStart (debate-engine-v2 §10.2)
    g.edge(g.latch("entResL", "wEntRes", e3), "world.d1sEntry")
    g.edge(e3, "world.d1Start")
    g.x("pickI", "d_epk - 1")
    e4 = at("eAns", f"d_seq == {SEQ_PICK}")
    g.edge(g.latch("pickCardL", g.tget("pickCard", "d1sSceneEntryCard", "id", "pickI"), e4), "world.d1sEntryCard")
    g.edge(e4, "world.d1sEntryAnswer")
    for k, v in (("seq", SEQ_ENTRY), ("pb", 0), ("intro", 0)):
        setn(e4, k, g.k(v))
    setn(e4, "ansAt", "soon")
    ansT = stage("ansG", "d_ansAt > 0 && now >= d_ansAt", "ansAt")
    for k, v in (("ev", 0), ("pb", 1)):
        setn(ansT, k, g.k(v))
    # ROUND-START HOOK (16.14; ref lines.round_start_event / press_steps): when the round about to be shown begins
    # (the engine's values after the playback), the press run plays its event before the round is shown
    # (staged_player zPrsEnd shows it), else the round is shown at once: 4 / 1 rounds left of the limit, that round
    # included (d1sRound, d1sRoundLimit) -> rounds_left_4 / rounds_left_1 (van_near / van_here); else the last round
    # of a stage that is not the final (d1sStageRound = the round of the stage, d1sStageLimit its limit) ->
    # stage_last_round (method_press / act1_press); each scene once. A future round-start event goes here.
    g.put("wPrsR", "world.d1sStageRound")
    g.put("wPrsL", "world.d1sStageLimit")
    g.put("wPrsF", "world.d1sStageFinal")
    g.put("wRndN", "world.d1Round")
    g.put("wRndL", "world.d1RoundLimit")
    g.x("prsLeft", "wRndL - wRndN + 1")
    g.x("prsEv", f"prsLeft == 4 ? {EV_LEFT4} : prsLeft == 1 ? {EV_LEFT1} : "
                 f"(wPrsF == 0 && wPrsL > 0 && wPrsR == wPrsL) ? {EV_STAGE_LAST} : 0")
    g.x("prsDue", "prsEv > 0")
    e5 = at("eRound1", f"d_seq == {SEQ_OPEN}")
    for k, v in (("seq", SEQ_DEBATE), ("pb", 0), ("intro", 0)):
        setn(e5, k, g.k(v))
    e6 = at("eRound", f"d_seq == {SEQ_DEBATE} && !outOver")
    for k, v in (("pb", 0), ("intro", 0)):
        setn(e6, k, g.k(v))
    e56 = g.merge("eRoundAny", e5, e6)
    setn(g.when("eShowG", e56, T("eShowOn", "!prsDue")), "rsAt", "endSoon")
    prsGo = g.when("ePrsG", e56, "prsDue_t")
    setn(prsGo, "prs", "prsEv")
    for k, v in (("zGo", 1), ("zPh", 3)):
        setn(prsGo, k, g.k(v))
    g.n("ovWonN", g.cmp("ovWon", "world.d1Outcome", g.k("win")))
    e7 = at("eOutro", f"d_seq == {SEQ_DEBATE} && outOver")
    for k, v in (("seq", SEQ_OUTRO), ("ev", 999), ("pb", 2), ("sub", 0)):
        setn(e7, k, g.k(v))
    setn(e7, "intro", g.x("outroFirst", f"ovWonN ? {INTRO_WIN} : {INTRO_LOSS}"))
    clear_fields(e7, "7")
    for pulse in (e6, e7):
        g.edge(pulse, g.eff(f"dHeldClr{pulse.split('.')[0]}", "atrium.map.set", "usD", key=g.k("dHeld"), value=g.k(0)))
    last_w, last_l = INTRO_WIN + len(LN.WIN_LINES) - 1, INTRO_LOSS + len(LN.LOSS_LINES) - 1
    g.x("outroLast", f"d_intro == {last_w} || d_intro == {last_l}")
    e8 = at("eOutroNx", f"d_seq == {SEQ_OUTRO} && !outroLast")
    for k, v in (("ev", 999), ("pb", 2), ("sub", 0)):
        setn(e8, k, g.k(v))
    setn(e8, "intro", g.x("outroNext", "d_intro + 1"))
    clear_fields(e8, "8")
    e9 = at("eResult", f"d_seq == {SEQ_OUTRO} && outroLast")
    for k, v in (("seq", SEQ_RESULT), ("ph", 3), ("pb", 0)):
        setn(e9, k, g.k(v))


def staged_ev_lists(g: Graph, T, lst, refresh: str) -> None:
    """The picker's evidence in two groups (ui-contracts d1sdebate ev_table / ev_bag): 抓住他的話, the table's (the
    claim list's evidence that is not in the bag, d1sTable's order with the no-evidence row after it) and the bag's
    (d1sBag); the exhibit tag (the host's evidence) and the bag's mark (its claims' source: 1 noted, 2 refused)."""
    for coll, typ in (("usEvT", "atrium.coll.clear"), ("usEvB", "atrium.coll.clear"), ("usEvX", "atrium.map.clear"),
                      ("usEvSrc", "atrium.map.clear")):
        g.edge(refresh, g.eff("rclr_" + coll, typ, coll))
    for sfx, item, each in (("", "eiEv", "evEach.each"), ("V", "veiEv", "vEvEach.each")):
        g.n(f"inBag{sfx}", g.contains(f"inBag{sfx}C", "d1sBag", item))
        g.edge(g.when(f"evTG{sfx}", each, T(f"evTOn{sfx}", f"!inBag{sfx}")),
               g.eff(f"evTAdd{sfx}", "atrium.coll.add", "usEvT", value=item))
        g.edge(g.when(f"evBG{sfx}", each, T(f"evBOn{sfx}", f"inBag{sfx}")),
               g.eff(f"evBAdd{sfx}", "atrium.coll.add", "usEvB", value=item))
        g.tget(f"evHost{sfx}", "d1sEvidence", "host", g.tfind(f"evHostRow{sfx}", "d1sEvidence", "id", item), "number")
        g.edge(each, g.eff(f"evXSet{sfx}", "atrium.map.set", "usEvX", key=item, value=g.cmp(f"evX{sfx}", f"evHost{sfx}", g.k(1))))
    g.mget("eiSrc", "d1sClaimSource", "ei")
    g.n("eiSrcN", g.cmp("eiSrcNC", "eiSrc", g.k("noted")))
    g.n("eiSrcT", g.cmp("eiSrcTC", "eiSrc", g.k("table")))
    g.edge(g.when("evSrcG", "evEach.each", "inBagC"), g.eff("evSrcSet", "atrium.map.set", "usEvSrc", key="eiEv",
                                                            value=g.x("eiSrcV", "eiSrcN ? 1 : eiSrcT ? 0 : 2")))
    g.edge("vEvEach.done", lst("evTList", f"ui.{UI}.ev_table", "usEvT",
                                   {"id": "item", "name": tref("d1uiEv", "id", "name"), "sel": "map:u1EvSel",
                                    "exhibit": "map:usEvX"}, localize=["name"]))
    g.edge("vEvEach.done", lst("evBList", f"ui.{UI}.ev_bag", "usEvB",
                                   {"id": "item", "name": tref("d1uiEv", "id", "name"), "sel": "map:u1EvSel",
                                    "src": "map:usEvSrc"}, localize=["name"]))


def staged_ports(g: Graph, T, setn, sets) -> None:
    """The d1sdebate ports d1debate does not have (ui-contracts d1sdebate): the stage header, his thesis and the
    stage's goal, the inspector's notebook, the pre-lock warning, the break-ready banner by §16.7, the entry exchange
    and the result overlay. Everything before round 1 is shown is empty (E6 V1)."""
    # ---- header (16.14: no stage number, name, pips, score or round of the stage; one line: the topic)
    g.x("sgStageOk", "!frRN && Ls_Stage >= 1")
    g.x("sgHeadOk", "!frSN && Ls_Stage >= 1")       # the topic line, from stage 1's opening on
    g.x("sgStageI", "max(1, Ls_Stage)")      # a key that exists before round 1 too (no warning)
    g.text("sgTopicN", g.fmt("sgTopicK", "UI_V2_SEG_D01_TOPIC_{a}", "sgStageI"))
    g.edge(g.sel("sgTopicOut", "sgHeadOk_t", g.textf("sgTopicT", key="UI_V2_SEG_TOPIC", topic="sgTopicN"), g.k("")),
           f"{P}.seg_topic")
    # ---- his thesis (16.14: the card and its state only; the goal and the links standing are not shown)
    g.tget("thLabel", "d1uiCard", "label", g.tfind("thRow", "d1uiCard", "id", "Ls_Thesis"))
    g.n("thHasN", g.cmp("thHas", "Ls_Thesis", g.k(""), "ne"))
    g.edge(g.text("thLabelT", g.sel("thLabelK", T("thOn", "sgStageOk && thHasN"), "thLabel", g.k(""))),
           f"{P}.thesis_label")
    st = "0"
    for c, w in enumerate(("unsaid", "on_chain", "down", "back_in_hand")):
        g.n(f"thS{c}", g.cmp(f"thS{c}C", "Ls_ThesisStatus", g.k(w)))
        st = f"thS{c} ? {c} : ({st})"
    g.edge(g.x("thState", st), f"{P}.thesis_state")
    # ---- Arthur's advice (16.14, ref lines.advice): how a topic is won, in the final stage the break requirement,
    # UI_V2_SEG_BREAK_READY instead while the break-ready banner is up (brReady when he is asked, kept in u1.advR;
    # design eb46710); only when the player asks him (ask, while choosing; not an engine input): his line in the tell
    # lines' box, in the slot of the round's own line of his (the last one), else the first free one, until the next
    # round is shown
    g.n("brAllN", g.cmp("brAllC", "Ls_BreakRow", g.k("all")))
    g.n("brNoneN", g.cmp("brNoneC", "Ls_BreakRow", g.k("none")))
    # the break-ready banner by §16.7 (replaces the chain-length rule): choosing in the final stage, he is off guard
    # for this round, and one more link reaches the requirement (all: 1; some: links standing + 1 >= need)
    g.x("brReady", "!frRN && d_ph == 1 && modeN == 0 && inFinal && L_Broken && !brNoneN && "
                   "(brAllN || Ls_LinksFinal + 1 >= Ls_BreakNeed)")
    goalBreak = ssel(g, "goalBrK", [("brAllC", g.text("goalAllT", g.k("UI_V2_SEG_BREAK_ALL"))),
                                    ("brNoneC", g.text("goalNoneT", g.k("UI_V2_SEG_BREAK_NONE")))],
                     g.textf("goalSomeT", key="UI_V2_SEG_BREAK_SOME", n="Ls_LinksFinal"))
    goalBreak = g.sel("goalRdySel", T("advROn", "d_advR == 1"), g.text("goalRdyT", g.k("UI_V2_SEG_BREAK_READY")),
                      goalBreak)
    advice = g.sel("goalSel", "inFinal_t", goalBreak, g.text("goalT", g.k("UI_V2_SEG_GOAL")))
    askP = g.when("askG", f"{P}.ask", T("askOn", "d_ph == 1 && !frRN"))
    setn(askP, "advR", g.x("advRV", "brReady ? 1 : 0"))
    setn("rs.out", "advR", g.k(0))
    g.n("h1ArN", g.cmp("h1ArC", "s_hintW", g.k("SPK_ARTHUR")))
    g.n("h2ArN", g.cmp("h2ArC", "s_hint2W", g.k("SPK_ARTHUR")))
    g.n("h1EmN", g.cmp("h1EmC", "s_hintK", g.k("")))
    setn(askP, "adv", g.x("advSlot", "h2ArN ? 2 : h1ArN ? 1 : h1EmN ? 1 : 2"))
    setn("rs.out", "adv", g.k(0))
    g.text("advWho", g.k("SPK_ARTHUR"))
    for n, port in ((1, "hint"), (2, "hint2")):
        T(f"adv{n}On", f"d_adv == {n}")
        g.edge(g.sel(f"adv{n}T", f"adv{n}On_t", advice, f"{port}T.text"), f"{P}.{port}")
        g.edge(g.sel(f"adv{n}W", f"adv{n}On_t", "advWho.text", f"{port}WT.text"), f"{P}.{port}_who")
    # ---- the notebook (16.14): a "done" line per finished topic (who is right, UI_V2_SEG_NOTE_DONE_*; kept to the
    # end), then the pending noted claim and the topic it waits for; the empty-state text when there is neither
    dones = []
    for i in range(1, CH.acts.n + 1):
        g.n(f"ndHas{i}N", g.cmp(f"ndHas{i}", f"Ls_StageResult{i}", g.k(""), "ne"))
        g.n(f"ndHeld{i}N", g.cmp(f"ndHeld{i}", f"Ls_StageResult{i}", g.k("held")))
        g.text(f"ndTopic{i}", g.k(f"UI_V2_SEG_D01_TOPIC_{i}"))
        done = g.sel(f"ndSel{i}", f"ndHeld{i}", g.textf(f"ndLose{i}", key="UI_V2_SEG_NOTE_DONE_LOSE", topic=f"ndTopic{i}"),
                     g.textf(f"ndWin{i}", key="UI_V2_SEG_NOTE_DONE_WIN", topic=f"ndTopic{i}"))
        g.edge(g.sel(f"ndOut{i}", T(f"ndOn{i}", f"!frRN && ndHas{i}N"), done, g.k("")), f"{P}.note_done{i}")
        dones.append(f"ndHas{i}N")
    g.tget("ntLabel", "d1uiClaim", "label", g.tfind("ntRow", "d1uiClaim", "id", "Ls_Noted"))
    g.n("ntHasN", g.cmp("ntHas", "Ls_Noted", g.k(""), "ne"))
    g.text("ntLabelT", "ntLabel")
    g.text("ntTopic", g.fmt("ntTopicK", "UI_V2_SEG_D01_TOPIC_{a}", g.x("ntStageI", "max(1, Ls_NotedStage)")))
    item = g.textf("ntItemT", key="UI_V2_SEG_NOTE_ITEM", claim="ntLabelT", topic="ntTopic")
    T("ntNone", " && ".join(f"!{d}" for d in dones))
    note = g.sel("ntSel", "ntHas", item, g.sel("ntEmptySel", "ntNone_t", g.text("ntEmptyT", g.k("UI_V2_SEG_NOTE_EMPTY")),
                                                g.k("")))
    g.edge(g.sel("ntOut", T("ntShow", "!frRN"), note, g.k("")), f"{P}.note_text")
    g.edge(g.b("ntOnB", g.x("ntOnV", "!frRN && ntHasN")), f"{P}.note_on")
    # ---- the pre-lock warning (d1sClaimSource of the chosen claim; argue / cut / dismantle while choosing); {topic}:
    # the topic of the claim's stage (16.14)
    g.mget("wnSrc", "d1sClaimSource", "s_claim")
    for w in ("noted", "blocked_noted", "blocked_past"):
        g.n(f"wn_{w}", g.cmp(f"wn_{w}C", "wnSrc", g.k(w)))
    g.x("wnOn", "d_ph == 1 && hasClaimN && (act == 1 || act == 2 || act == 3)")
    g.x("wnKind", "!wnOn ? 0 : wn_noted ? 1 : (wn_blocked_noted || wn_blocked_past) ? 2 : 0")
    g.edge("wnKind", f"{P}.warn_kind")
    g.tget("wnStageN", "d1sClaim", "stage", g.tfind("wnRow", "d1sClaim", "id", "s_claim"), "number")
    g.text("wnTopic", g.fmt("wnTopicK", "UI_V2_SEG_D01_TOPIC_{a}", g.x("wnStageI", "max(1, wnStageN)")))
    note_w = g.textf("wnNoteT", key="UI_V2_SEG_WARN_NOTE", topic="wnTopic")
    g.tget("wnPsy", "d1uiClaim", "psych", "scRow", "number")
    note_w = g.sel("wnNoteSel", T("wnPsyOn", "wnPsy == 1"),
                   g.fmt("wnNotePsy", "{a}{b}", note_w, g.text("wnPsyT", g.k("UI_V2_SEG_WARN_NOTE_PSYCH"))), note_w)
    warn = ssel(g, "wnText", [(T("wnK1", "wnKind == 1"), note_w),
                              (T("wnK2", "wnKind == 2 && wn_blocked_noted"), g.text("wnNotedT", g.k("UI_V2_SEG_WARN_NOTED"))),
                              (T("wnK3", "wnKind == 2 && wn_blocked_past"), g.text("wnPastT", g.k("UI_V2_SEG_WARN_PAST")))],
                g.k(""))
    g.edge(warn, f"{P}.warn_text")
    # ---- the break-ready banner (brReady, with Arthur's advice above)
    g.edge("brReady_t", f"{P}.ronpa_ready")
    # ---- the entry exchange
    dd = drama_data()
    g.edge(g.b("entOnB", g.x("entOnV", "d_eon == 1")), f"{P}.ent_on")
    g.edge(g.b("entChB", g.x("entChV", f"d_seq == {SEQ_CARDS}")), f"{P}.ent_choose")
    for i, r in enumerate(dd["d1sSceneEntryCard"], start=1):
        g.edge(g.text(f"entC{i}", g.k(r["key"])), f"{P}.ent_c{i}")
    wt = g.textf("entWrongT", key="UI_V2_SEG_ENTRY_WRONG", n=g.p("d_ew"), max=g.k(dd["d1sSceneEntry"][0]["failAt"]))
    g.edge(g.sel("entWrongOut", "entOnV_t", wt, g.k("")), f"{P}.ent_wrong_text")
    pkV = g.put("pkV", f"{P}.ent_pick")
    pk = g.when("entPickG", f"{P}.ent_pick.emitted", T("entPickOn", f"d_seq == {SEQ_CARDS} && pkV >= 1 && pkV <= 3"))
    # right or wrong: the picked card against the answer of the reason being asked (dRsn)
    g.tget("pkCard", "d1sSceneEntryCard", "id", g.x("pkI", "pkV - 1"))
    g.tget("pkAns", "d1sSceneEntryReason", "answer",
           g.tfind("pkAnsRow", "d1sSceneEntryReason", "reason", g.tostr("pkRsnT", "dz_dRsn")))
    g.n("pkRightN", g.cmp("pkRight", "pkCard", "pkAns"))
    for k, v in (("seq", SEQ_PICK), ("ph", 2), ("sub", 0), ("ev", 999)):
        setn(pk, k, g.k(v))
    # a wrong pick plays its step (the card's text, intro 3); a right one goes straight to the answer (pb 1: no
    # record left, the batch ends and the answer is sent)
    setn(pk, "intro", g.x("pkIntro", f"pkRightN ? 0 : {INTRO_PICK}"))
    setn(pk, "pb", g.x("pkPb", "pkRightN ? 1 : 2"))
    setn(pk, "epk", "pkV")
    for coll in ("u1F", "u1N", "u1G", "u1GN"):
        g.edge(pk, g.eff(f"pkClr_{coll}", "atrium.coll.clear", coll))
    # ---- the result overlay
    g.x("resOn", f"d_seq == {SEQ_RESULT}")
    g.edge("resOn_t", f"{P}.res_on")
    resK = g.sel("resTitleK", "ovWon", g.k("UI_V2_SEG_RES_WIN"), g.k("UI_V2_SEG_RES_LOSE"))
    g.edge(g.sel("resTitleOut", "resOn_t", g.text("resTitleT", resK), g.k("")), f"{P}.res_title")
    g.put("wGrade", "world.d1Grade")
    g.text("resGradeN", g.fmt("resGradeK", "UI_V2_GRADE_{a}", g.x("wGradeI", "clamp(wGrade, 1, 5)")))
    g.text("resGradeL", g.k("UI_V2_GRADE_LABEL"))
    gr = g.sel("resGradeF", "langEnC", g.fmt("resGradeEn", "{a}: {b}", "resGradeL", "resGradeN"),
               g.fmt("resGradeZh", "{a}\u3000{b}", "resGradeL", "resGradeN"))
    g.edge(g.sel("resGradeOut", "resOn_t", gr, g.k("")), f"{P}.res_grade")
    g.edge(g.sel("resRoundsOut", "resOn_t", g.textf("resRoundsT", key="UI_V2_RESULT_ROUNDS", n="L_Round"), g.k("")),
           f"{P}.res_rounds")
    # one row per topic (16.14): who was right on it, as the notebook says it (UI_V2_SEG_NOTE_DONE_*); no number,
    # no stage name, no score
    for i in range(1, CH.acts.n + 1):
        g.put(f"wRes{i}", f"world.d1sStageResult{i}")
        g.n(f"resS{i}HeldN", g.cmp(f"resS{i}Held", f"wRes{i}", g.k("held")))
        line = g.sel(f"resS{i}F", f"resS{i}Held",
                     g.textf(f"resS{i}L", key="UI_V2_SEG_NOTE_DONE_LOSE", topic=f"ndTopic{i}"),
                     g.textf(f"resS{i}W", key="UI_V2_SEG_NOTE_DONE_WIN", topic=f"ndTopic{i}"))
        g.n(f"resS{i}HasN", g.cmp(f"resS{i}Has", f"wRes{i}", g.k(""), "ne"))
        g.edge(g.sel(f"resS{i}Out", T(f"resS{i}On", f"resOn && resS{i}HasN"), line, g.k("")), f"{P}.res_s{i}")
    # the button: 回到標題 in the debate-only row (world.d1Dev), 繼續 in the whole chapter (docs/flows.md §4.17: the
    # step ends, the result step follows)
    g.edge(g.text("resBackT", g.sel("resBackK", "world.d1Dev", g.k("UI_V2_BACK_TITLE"), g.k("BTN_RES_CONTINUE"))),
           f"{P}.res_back_text")
    back = g.when("resBackG", f"{P}.res_back", "resOn_t")
    g.edge(g.when("resBackDev", back, "world.d1Dev"), "world.d1sBack")
    g.n("resDevN", "world.d1Dev")
    g.edge(g.when("resNextG", back, T("resNextOn", "!resDevN")), "world.stepDone")
    for k, v in (("seq", 0), ("ph", 0)):
        setn(back, k, g.k(v))
