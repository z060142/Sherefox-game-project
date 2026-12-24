"""Seeded staged debates played through the drama oracle (lines.staged_debate_steps), for the coverage test
(test_v2_drama_lines.py). Three players: the simple bot (play.bot, table only), a random legal player (also plays
from the bag) and a scene seeker (random legal moves, preferring a move whose claim still has an unplayed scene)."""

import random

from sherefox_ref.v2 import drama as D
from sherefox_ref.v2 import lines as LN
from sherefox_ref.v2.data import load_chapter
from sherefox_ref.v2.legal import legal_moves
from sherefox_ref.v2.model import PA, Loadout, initial_state
from sherefox_ref.v2.play import bot
from sherefox_ref.v2.policy import RngChooser, decide
from sherefox_ref.v2.resolve import debate_start_events, resolve_round
from sherefox_ref.v2.rng import DebateRng

CH = load_chapter("d01s")
NOTES = ("PN1", "PN2", "PN3", "PN4", "OBS01")
CARRY = {
    "full": Loadout(("E03", "E04", "E05", "E06", "E07", "E08", "E10", "E11"), ("A01", "A04"), NOTES),
    "psych": Loadout(("E02", "E03", "E04", "E06", "E08", "E09", "E10", "P1"), ("A02",), ("PN3", "OBS01")),
    "min": Loadout(("E03", "E08", "E11"), (), ()),
    "clock": Loadout(("E02", "E03", "E04", "E05", "E06", "E08", "E10", "E12"), ("A01", "A02"), NOTES),
    "liars": Loadout(("E02", "E04", "E09", "E10", "E11", "E12"), ("A04",), ("PN4",)),
    "cutters": Loadout(("E02", "E03", "E05", "E06", "E07", "E08", "E10", "E11"), ("A01", "A04"), NOTES),
}
PICKS = (("ENT1", "ENT2", "ENT3"), ("ENT1", "ENT3", "ENT2", "ENT3"), ("ENT2", "ENT1", "ENT3", "ENT2", "ENT1"),
         ("ENT1", "ENT3", "ENT2", "ENT1", "ENT2"))


def picks_for(seed: int) -> tuple:
    return PICKS[seed % len(PICKS)]


def entry_result(picks) -> str:
    from sherefox_ref.v2 import entry as E
    es, _ = E.play_answers(CH, picks)
    return es.result


def _claim_scenes():
    dr = D.load()
    out = {}
    for r in dr.index:
        if r.kind == "scene" and set(r.events) & set(D.CLAIM_EVENTS):
            for c in r.claims:
                out.setdefault(c, []).append(r)
    return out


def seeker(s, t, rnd: random.Random, memo_played: set):
    """Random legal move, but a move whose claim has a scene is taken first (two in three), a new one first."""
    moves = legal_moves(s)
    cs = _claim_scenes()
    want = [m for m in moves if m.claim in cs and m.kind in (PA.ARGUE, PA.INTERCEPT, PA.DISMANTLE)]
    fresh = [m for m in want if (m.kind, m.claim) not in memo_played]
    want = fresh or want
    if want and rnd.random() < 0.67:
        return want[rnd.randrange(len(want))]
    return moves[rnd.randrange(len(moves))]


def debate(carry: str, seed: int, player: str):
    """Play one staged debate; returns (picks, start events, rounds [(s, pa, oa)], tells, events per round)."""
    lo = CARRY[carry]
    picks = picks_for(seed)
    chooser = RngChooser(DebateRng(seed))
    rnd = random.Random(seed * 7 + len(player))
    s = initial_state(lo, CH, entry_result(picks))
    start = debate_start_events(s)
    rounds, tells, evs = [], [], []
    played: set = set()
    for _ in range(40):
        if s.outcome:
            break
        d = decide(s, chooser)
        if player == "bot":
            pa = bot(s, d.tell)
        elif player == "random":
            moves = legal_moves(s)
            pa = moves[rnd.randrange(len(moves))]
        else:
            pa = seeker(s, d.tell, rnd, played)
        s2, ev = resolve_round(s, pa, d.action)
        rounds.append((s, pa, d.action))
        tells.append(d.tell)
        evs.append(ev)
        played.add((pa.kind, pa.claim))
        s = s2
    return picks, start, rounds, tells, evs


def run(carry: str, seed: int, player: str):
    picks, start, rounds, tells, evs = debate(carry, seed, player)
    out = LN.staged_debate_steps(CH, picks, start, rounds, tells)
    return out, rounds, evs
