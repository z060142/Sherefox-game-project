"""Whole staged debates (00_core_rules.md §16, rules 0.7.1; data d01s) as forced-opponent replays.

Same mechanism as routes.py: each round is (player action, opponent action, tell or None); ``replay`` feeds the
opponent's move straight into resolve_round (the policy is bypassed) and records, per round, whether the policy
could have produced that move (``policy.possible_decisions``). A round written without a tell takes the first tell
the policy could show with that move (a clear one if possible); when the policy cannot produce the move at all the
round is marked "no" and the tell left empty.

    uv run python -m sherefox_ref.v2.routes_acts [out.md]     (default: ./routes_acts.md)

writes the per-round tables the designers read (ref/routes_acts.md; tests/test_v2_acts_routes.py checks it is
current).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from . import known as K
from .data import load_chapter
from .model import (
    OA, PA, RES_HELD, RES_PENDING, RES_WON_LINKS, RES_WON_THESIS, SRC_NO_CLAIM, TH_CHAIN, TH_DOWN, TH_HAND,
    TH_UNSAID, Clarity, Loadout, OpponentAction, PlayerAction, State, initial_state,
)
from .policy import possible_decisions
from .resolve import debate_start_events, resolve_round
from .results import compute

AT, FO, RE, PR, LAST, NONE = OA.ATTACK, OA.FORCE, OA.REBUT, OA.PARRY, OA.LAST, OA.NONE
NOTES = ("PN1", "PN2", "PN3", "PN4", "OBS01")


def argue(claim, guard=False):
    return PlayerAction(PA.ARGUE, claim, guard=guard)


def cut(claim, guard=False):
    return PlayerAction(PA.INTERCEPT, claim, guard=guard)


def dismantle(claim, target, guard=False):
    return PlayerAction(PA.DISMANTLE, claim, target, guard=guard)


def stall(guard=False):
    return PlayerAction(PA.STALL, guard=guard)


def end_cut(claim):
    return PlayerAction(PA.CUT, claim)


def accept():
    return PlayerAction(PA.ACCEPT)


def opp(kind, card=None):
    return OpponentAction(kind, card)


@dataclass(frozen=True)
class Route:
    name: str
    title: str
    loadout: Loadout
    entry: str  # "won" / "lost" (§16.10)
    rounds: tuple  # ((PlayerAction, OpponentAction, Tell | None), ...)


FULL = ("E03", "E04", "E05", "E06", "E07", "E08", "E10", "E11")

ROUTES = {
    "1": Route("1", "entry won; both stages won by knocking the thesis down; break in the final stage with one "
               "link while he is off guard",
               Loadout(FULL, ("A01", "A04"), NOTES), "won", (
                   (stall(), opp(AT, "F1"), None),
                   (cut("01A"), opp(FO, "L2"), None),
                   (stall(), opp(AT, "F2"), None),
                   (cut("11B"), opp(AT, "L1"), None),
                   (argue("07A"), opp(PR), None),
                   (accept(), opp(LAST, "K1"), None),
               )),
    "2": Route("2", "entry lost (stage 1 has 2 rounds); stage 1 held by him; stage 2 won by two standing links; "
               "keystone break by dismantling L2 in the final stage",
               Loadout(FULL, ("A01", "A04"), NOTES), "lost", (
                   (stall(), opp(AT, "F1"), None),
                   (argue("01C"), opp(AT, "L2"), None),
                   (argue("03B"), opp(FO, "F2"), None),
                   (argue("04A"), opp(AT, "L1"), None),
                   (argue("11A"), opp(PR), None),
                   (stall(), opp(RE), None),
                   (dismantle("06A", "L2"), opp(PR), None),
                   (end_cut("04B"), opp(LAST, "K1"), None),
               )),
    "3": Route("3", "Irene's testimony (E11) noted in stage 1, recalled when stage 2 opens, and needed for the "
               "two standing links; he picked up E07, so his last card (P07) hits and the debate goes on",
               Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E11"), ("A01", "A02"), NOTES), "won", (
                   (argue("11A"), opp(AT, "F1"), None),
                   (cut("06A"), opp(AT, "L2"), None),
                   (stall(), opp(RE), None),
                   (argue("02A"), opp(AT, "F2"), None),
                   (stall(), opp(AT, "L1"), None),
                   (cut("10A"), opp(RE), None),
                   (argue("08A"), opp(PR), None),
                   (accept(), opp(LAST, "P07"), None),
                   (argue("10A"), opp(FO, "L5"), None),
                   (argue("04A"), opp(PR), None),
               )),
    "4": Route("4", "a second bag pick in the same stage is blocked (the notebook holds one), and a pick from a "
               "stage already discussed is blocked",
               Loadout(FULL, ("A01", "A04"), NOTES), "won", (
                   (argue("10A"), opp(RE), None),
                   (argue("08B"), opp(FO, "F1"), None),
                   (argue("08A"), opp(AT, "L2"), None),
                   (dismantle("01A", "L2"), opp(AT, "F2"), None),
                   (cut("03A"), opp(FO, "L1"), None),
                   (dismantle("06A", "L2"), opp(PR), None),
                   (end_cut("04B"), opp(LAST, "K1"), None),
               )),
    "5": Route("5", "both stages lost: no break possible; ground down to zero and the endgame",
               Loadout(FULL, ("A01", "A04"), NOTES), "won", (
                   (stall(), opp(PR), None),
                   (stall(), opp(RE), None),
                   (argue("W1A"), opp(AT, "L2"), None),
                   (argue("11A"), opp(AT, "F2"), None),
                   (stall(), opp(RE), None),
                   (stall(), opp(AT, "L1"), None),
                   (argue("01A"), opp(PR), None),
                   (argue("04B"), opp(PR), None),
                   (argue("05A"), opp(AT, "L5"), None),
                   (stall(), opp(RE), None),
                   (argue("04A"), opp(PR), None),
                   (argue("03A"), opp(FO, "F3"), None),
                   (cut("08A"), opp(AT, "L3"), None),
                   (argue("11B"), opp(PR), None),
                   (end_cut("04B"), opp(LAST, "K1"), None),
               )),
    "6": Route("6", "the time limit with the player ahead",
               Loadout(FULL, ("A01", "A04"), NOTES), "won", (
                   (argue("06A"), opp(PR), None),
                   (argue("05A"), opp(RE), None),
                   (cut("01A"), opp(AT, "L2"), None),
                   (argue("04A"), opp(PR), None),
                   (argue("11B"), opp(RE), None),
                   (argue("03A"), opp(AT, "L1"), None),
                   (argue("11A"), opp(RE), None),
                   (stall(), opp(PR), None),
                   (argue("10A"), opp(RE), None),
                   (argue("W1A"), opp(RE), None),
                   (stall(), opp(PR), None),
                   (argue("07A"), opp(RE), None),
                   (stall(), opp(PR), None),
                   (argue("07B"), opp(RE), None),
                   (stall(), opp(PR), None),
                   (argue("08A"), opp(RE), None),
               )),
    "7": Route("7", "the time limit with him ahead",
               Loadout(FULL, ("A01", "A04"), NOTES), "won", (
                   (argue("06A"), opp(PR), None),
                   (stall(), opp(PR), None),
                   (stall(), opp(AT, "L2"), None),
                   (dismantle("06A", "L2"), opp(AT, "F2"), None),
                   (dismantle("06A", "L2"), opp(FO, "L1"), None),
                   (dismantle("01A", "L2"), opp(AT, "U1"), None),
                   (dismantle("03A", "L1"), opp(RE), None),
                   (dismantle("06A", "L2"), opp(PR), None),
                   (stall(), opp(AT, "L5"), None),
                   (argue("11A"), opp(FO, "F3"), None),
                   (stall(), opp(RE), None),
                   (stall(), opp(AT, "L3"), None),
                   (stall(), opp(PR), None),
                   (argue("W1A"), opp(RE), None),
                   (argue("05A"), opp(RE), None),
                   (argue("03B"), opp(PR), None),
               )),
    "8": Route("8", "a stage won by two links whose thesis stays on his chain; he uses it again in the final stage",
               Loadout(FULL, ("A01", "A04"), NOTES), "won", (
                   (argue("01C"), opp(AT, "F1"), None),
                   (cut("06A"), opp(FO, "L2"), None),
                   (argue("11B"), opp(PR), None),
                   (argue("11A"), opp(AT, "F2"), None),
                   (argue("04A"), opp(AT, "L1"), None),
                   (dismantle("03A", "L1"), opp(PR), None),
                   (cut("10A"), opp(FO, "L5"), None),
                   (cut("04B"), opp(FO, "L4"), None),
                   (cut("11B"), opp(AT, "L1"), None),
                   (argue("08A"), opp(PR), None),
                   (end_cut("04B"), opp(LAST, "K1"), None),
               )),
}


@dataclass
class Replay:
    states: list  # states[0] = before round 1, states[i] = after round i
    events: list  # events[0] = the debate start's events, events[i] = events of round i
    tells: list  # tells[i] = the tell of round i (None for round 0)
    producible: list  # producible[i] = the policy could produce round i's move (None for round 0)
    sources: list  # sources[i] = §16.3 source of round i's command


def _tell_for(s: State, oa: OpponentAction):
    """The first tell the policy can show with this move (clear first), or None if it cannot make the move."""
    keys = [k for (kind, card, k) in possible_decisions(s) if kind == oa.kind and card == oa.card]
    if not keys:
        return False, None
    keys.sort(key=lambda k: (k is None, k and k[0] != Clarity.CLEAR, repr(k)))
    return True, keys[0]


def replay(route: Route | str) -> Replay:
    if isinstance(route, str):
        route = ROUTES[route]
    s = initial_state(route.loadout, load_chapter("d01s"), route.entry)
    rp = Replay([s], [debate_start_events(s)], [None], [None], [None])
    for item in route.rounds:
        pa, oa = item[0], item[1]
        if s.outcome:
            break
        ok, key = _tell_for(s, oa)
        if len(item) > 2 and item[2] is not None:
            key = item[2].key()
            ok = any(k == key for (_, _, k) in possible_decisions(s))
        rp.producible.append(ok)
        rp.tells.append(key)
        rp.sources.append(K.source_of(s, pa))
        s, ev = resolve_round(s, pa, oa)
        rp.states.append(s)
        rp.events.append(ev)
    return rp


# --------------------------------------------------------------------------- the tables

ACT_WORDS = {PA.ARGUE: "argue", PA.INTERCEPT: "cut", PA.DISMANTLE: "dismantle", PA.STALL: "stall",
             PA.CUT: "endgame cut", PA.ACCEPT: "accept", PA.LAST_STAND: "last stand"}
OPP_WORDS = {AT: "attack", FO: "force", RE: "rebut", PR: "parry", LAST: "last card", NONE: "none"}
RESULT_WORDS = {RES_PENDING: "-", RES_WON_THESIS: "won: thesis down", RES_WON_LINKS: "won: two links",
                RES_HELD: "held by him"}
THESIS_WORDS = {TH_UNSAID: "not said", TH_CHAIN: "on his chain", TH_DOWN: "down", TH_HAND: "back in his hand"}

COLUMNS = ("round", "stage", "round in stage", "table", "player", "opponent", "tell producible", "source",
           "noted / recalled", "her chain", "his chain", "links standing in stage", "thesis", "stage result",
           "stages won", "her credibility", "his credibility", "psych P / G / A", "stances", "outcome")


def _stage_name(ch, st: int) -> str:
    a = ch.acts
    issue = a.order[st - 1]
    word = "final" if st == a.final else f"stage {st}"
    return f"{word} {issue}({a.names.get(issue, '')})"


def _table(s: State) -> str:
    a = s.ch.acts
    if s.in_final():
        return "everything"
    ev = [e for e, st in a.ev_stage.items() if st == s.stage and K.has_evidence(s, e)]
    ev += [c for c, st in a.claim_stage.items() if st == s.stage]
    return " ".join(ev) or "-"


def _player(pa: PlayerAction) -> str:
    out = ACT_WORDS[pa.kind]
    if pa.claim:
        out += f" {pa.claim}"
    if pa.target:
        out += f" on {pa.target}"
    if pa.guard:
        out += " + cover"
    return out


def _opp(oa: OpponentAction) -> str:
    return OPP_WORDS[oa.kind] + (f" {oa.card}" if oa.card else "")


def _num(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def _outcome(ev: list) -> str:
    words = []
    for e in ev:
        k = e["kind"]
        if k == "keystone_break":
            words.append(f"keystone break ({e['via']} {e['card']})")
        elif k == "ronpa" and e["via"] == "chain":
            words.append("break")
        elif k == "reverse_ronpa":
            words.append("reverse break")
        elif k == "endgame":
            words.append(f"endgame ({'break' if e['trigger'] == 'ronpa' else 'zero'})")
        elif k == "last_card":
            words.append(f"last card {e['card']} {'cut' if e['cut'] else 'hits'}")
        elif k == "round_limit":
            words.append(f"time limit ({e['ahead']} ahead: {e['player_pct']:.0%} vs {e['opp_pct']:.0%})")
        elif k == "debate_over":
            words.append(f"{e['outcome']} grade {e['grade']} ({e['reason']})")
        elif k == "thesis_void":
            words.append(f"{e['card']} void")
        elif k == "retract_card":
            words.append(f"{e['card']} to his hand")
        elif k == "card_dropped":
            words.append(f"{e['card']} leaves his hand")
        elif k == "stage_open" and e["final"]:
            words.append("final stage opens")
        elif k == "stage_open":
            words.append(f"stage {e['stage']} opens")
    return "; ".join(words) or "-"


def rows(route: Route | str) -> list:
    route = ROUTES[route] if isinstance(route, str) else route
    rp = replay(route)
    ch = rp.states[0].ch
    out = []
    for i in range(1, len(rp.states)):
        b, s, ev = rp.states[i - 1], rp.states[i], rp.events[i]
        pa, oa = route.rounds[i - 1][0], route.rounds[i - 1][1]
        st = b.stage
        noted = next((e for e in ev if e["kind"] == "claim_noted"), None)
        blocked = next((e for e in ev if e["kind"] == "claim_blocked"), None)
        recalled = next((e for e in ev if e["kind"] == "recall_land"), None)
        nr = []
        if noted:
            nr.append(f"noted {noted['claim']}")
        if blocked:
            nr.append(f"blocked {blocked['claim']} ({blocked['reason'].replace('_', ' ')})")
        if recalled:
            nr.append(f"{recalled['claim']} recalled at the next opening")
        if b.note and not noted and not recalled:
            nr.append(f"pending {b.note}")
        mode = "endgame" if b.endgame else "last stand" if b.player_locked else None
        stances = []
        if s.broken_until >= s.round:
            stances.append("he is off guard")
        if s.shisshu:
            stances.append("she is off balance")
        if s.hachiku:
            stances.append(f"momentum {s.hachiku}")
        res = s.stage_result[st - 1] if st <= ch.acts.n else RES_PENDING
        ended = any(e["kind"] == "stage_end" for e in ev)
        out.append({
            "round": str(i),
            "stage": _stage_name(ch, st) + (f" ({mode})" if mode else ""),
            "round in stage": str(b.stage_round + 1) + (f" of {b.stage_limit}" if b.stage_limit else ""),
            "table": _table(b),
            "player": _player(pa),
            "opponent": _opp(oa),
            "tell producible": "yes" if rp.producible[i] else "no",
            "source": "-" if rp.sources[i] == SRC_NO_CLAIM else rp.sources[i].replace("_", " "),
            "noted / recalled": "; ".join(nr) or "-",
            "her chain": " ".join(n.claim + ("(x)" if n.cracked else "") + f"[{n.stage}]"
                                  for n in s.player_chain) or "-",
            "his chain": " ".join(n.card for n in s.opp_chain) or "-",
            "links standing in stage": str(s.links_from(st)),
            "thesis": f"{ch.acts.thesis(st)} {THESIS_WORDS[s.thesis[st - 1]]}",
            "stage result": RESULT_WORDS[res] if ended else "-",
            "stages won": str(s.stages_won),
            "her credibility": _num(s.player_hp),
            "his credibility": _num(s.opp_hp),
            "psych P / G / A": " / ".join(_num(x) for x in s.psych_end),
            "stances": ", ".join(stances) or "-",
            "outcome": _outcome(ev),
        })
    return out


def markdown() -> str:
    lines = [
        "# Staged debate routes (generated)",
        "",
        "Generated by `uv run python -m sherefox_ref.v2.routes_acts` from `ref/src/sherefox_ref/v2/routes_acts.py`;",
        "do not edit (tests/test_v2_acts_routes.py checks that it is current). Rules: 00_core_rules.md section 16",
        "(0.7.1), data: v2/demo/debate_data_acts.json (b80cdc8). Forced-opponent replays: his moves are written",
        "out; \"tell producible\" says whether his AI could have made that move in that state.",
        "",
        "Reading the columns: \"her chain\" lists her links with `(x)` for a crack and `[n]` for the stage the",
        "link landed in (1, 2 = stages, 3 = the final stage). \"links standing in stage\" counts the links of the",
        "round's stage still on her chain. \"noted / recalled\": a recalled link lands when the next stage opens,",
        "at the end of the round named. \"stances\" are carried into the next round. Credibility: hers of 140,",
        "his of 230.",
        "",
    ]
    for name, r in ROUTES.items():
        lo = r.loadout
        rp = replay(r)
        last = rp.states[-1]
        lines += [f"## Route {name}: {r.title}", "",
                  f"Carried: {' '.join(lo.carried)}; appraisals: {' '.join(lo.appraisals) or '-'}; "
                  f"notes: {' '.join(lo.notes) or '-'}; entry: {r.entry} "
                  f"(stage 1 has {rp.states[0].stage_limit} rounds).", ""]
        lines.append("| " + " | ".join(COLUMNS) + " |")
        lines.append("|" + " --- |" * len(COLUMNS))
        for row in rows(r):
            lines.append("| " + " | ".join(row[c] for c in COLUMNS) + " |")
        if last.outcome:
            res = compute(last)
            lines += ["", f"Result: {res.outcome}, grade {res.grade} ({res.reason}), {res.rounds} rounds."]
        else:
            lines += ["", "Result: the route ends before the debate does."]
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    out = Path(argv[0]) if argv else Path("routes_acts.md")
    out.write_text(markdown(), encoding="utf-8", newline="\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
