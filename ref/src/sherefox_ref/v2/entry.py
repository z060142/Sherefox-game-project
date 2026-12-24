"""§16.10 進入事態 (acts.entry): the small exchange before the staged debate (00_core_rules.md §16.10, rules 0.7.1).

The host gives his reasons in order; the player answers each with one observation card. A wrong pick counts one
mistake and the same reason is asked again; at ``fail_at_wrong`` cumulative mistakes the entry is lost. It changes
nothing but the first stage's round limit (``on_fail``): no credibility, psych, chain or round count. Pure: every
function returns a new EntryState and the events, named after scene_index.csv's ``event`` column (entry_start,
entry_reason, entry_correct, entry_wrong, entry_end).

SPEC-QUESTION (rules silent): any of the observation cards may be picked for any reason; a card already used
correctly is simply wrong for another reason (as the old warm-up's d01_extra.json `warmup_play` ruling).
"""

from __future__ import annotations

from dataclasses import dataclass

from .data import Chapter
from .model import IllegalAction


@dataclass(frozen=True)
class EntryState:
    reason: int = 0  # index of the reason being asked (0-based)
    wrong: int = 0  # cumulative wrong picks
    result: str | None = None  # "won" / "lost" once over


def start(ch: Chapter) -> tuple[EntryState, list]:
    e = _entry(ch)
    return EntryState(), [{"kind": "entry_start"}, {"kind": "entry_reason", "reason": e.reasons[0][0]}]


def answer(ch: Chapter, es: EntryState, card: str) -> tuple[EntryState, list]:
    e = _entry(ch)
    if es.result is not None:
        raise IllegalAction("the entry is over")
    if card not in e.cards:
        raise IllegalAction(f"unknown observation card {card}")
    rid, right = e.reasons[es.reason]
    if card == right:
        ev = [{"kind": "entry_correct", "reason": rid, "card": card}]
        nxt = es.reason + 1
        if nxt == len(e.reasons):
            return EntryState(nxt, es.wrong, "won"), ev + [{"kind": "entry_end", "won": True, "wrong": es.wrong}]
        return EntryState(nxt, es.wrong), ev + [{"kind": "entry_reason", "reason": e.reasons[nxt][0]}]
    wrong = es.wrong + 1
    ev = [{"kind": "entry_wrong", "reason": rid, "card": card, "wrong": wrong}]
    if wrong >= e.fail_at:
        return EntryState(es.reason, wrong, "lost"), ev + [{"kind": "entry_end", "won": False, "wrong": wrong}]
    return EntryState(es.reason, wrong), ev + [{"kind": "entry_reason", "reason": rid}]


def first_stage_limit(ch: Chapter, result: str) -> int:
    """The only consequence (§16.10, acts.entry.on_fail)."""
    e = _entry(ch)
    if result == "lost":
        return e.first_limit_on_fail
    return ch.acts.limits[0]


def play_answers(ch: Chapter, cards) -> tuple[EntryState, list]:
    """Run the whole entry with the given picks in order (stops when it is over)."""
    es, ev = start(ch)
    for c in cards:
        if es.result is not None:
            break
        es, more = answer(ch, es, c)
        ev += more
    return es, ev


def _entry(ch: Chapter):
    if ch.acts is None or ch.acts.entry is None:
        raise IllegalAction("this chapter has no entry exchange")
    return ch.acts.entry
